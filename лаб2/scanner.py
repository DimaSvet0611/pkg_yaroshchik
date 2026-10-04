import os
import queue
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from parsers import EXT_TO_FORMAT, read_metadata

SUPPORTED_EXT = set(EXT_TO_FORMAT.keys())


def iter_image_files(folder: str):
    stack = [folder]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            ext = os.path.splitext(entry.name)[1].lower()
                            if ext in SUPPORTED_EXT:
                                yield entry.path
                    except OSError:
                        continue
        except OSError:
            continue


class ScanJob:
    def __init__(self, folder: str, max_workers: int | None = None):
        self.folder = folder
        self.max_workers = max_workers or min(32, (os.cpu_count() or 4) * 5)
        self.result_queue: "queue.Queue" = queue.Queue()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self._thread.start()

    def cancel(self):
        self._stop.set()

    def _run(self):
        files = list(iter_image_files(self.folder))
        self.result_queue.put(('total', len(files)))
        if not files:
            self.result_queue.put(('done', None))
            return
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futures = {pool.submit(read_metadata, p): p for p in files}
            for fut in as_completed(futures):
                if self._stop.is_set():
                    break
                path = futures[fut]
                info = fut.result()
                info['path'] = path
                info['name'] = os.path.basename(path)
                self.result_queue.put(('row', info))
        self.result_queue.put(('done', None))
