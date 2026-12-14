import os
import time
import tkinter as tk
from tkinter import ttk, filedialog

from scanner import ScanJob

try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

COLUMNS = [
    ('name', 'Имя файла', 260),
    ('format', 'Формат', 70),
    ('wh', 'Размер, px', 110),
    ('dpi', 'Разрешение, dpi', 150),
    ('depth', 'Глубина цвета', 230),
    ('compression', 'Сжатие', 170),
    ('status', 'Статус', 260),
]


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Лаб.2 — Чтение метаданных изображений (Python)")
        self.geometry("1150x650")
        self.job = None
        self.t0 = 0
        self.all_rows = []
        self.row_by_item = {}
        self._build_ui()

    def _build_ui(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill='x')
        ttk.Button(top, text="Выбрать папку…", command=self.pick_folder).pack(side='left')
        self.folder_lbl = ttk.Label(top, text="Папка не выбрана", foreground='#666')
        self.folder_lbl.pack(side='left', padx=10)
        self.scan_btn = ttk.Button(top, text="Сканировать", command=self.start_scan, state='disabled')
        self.scan_btn.pack(side='left', padx=10)

        search_frame = ttk.Frame(self, padding=(10, 0))
        search_frame.pack(fill='x')
        ttk.Label(search_frame, text="Фильтр по имени:").pack(side='left')
        self.search_var = tk.StringVar()
        self.search_var.trace_add('write', lambda *_: self.apply_filter())
        ttk.Entry(search_frame, textvariable=self.search_var).pack(side='left', fill='x', expand=True, padx=6)

        prog = ttk.Frame(self, padding=10)
        prog.pack(fill='x')
        self.progress = ttk.Progressbar(prog, mode='determinate')
        self.progress.pack(fill='x')
        self.status_lbl = ttk.Label(prog, text="Выберите папку с изображениями.")
        self.status_lbl.pack(anchor='w', pady=(4, 0))

        table_frame = ttk.Frame(self, padding=10)
        table_frame.pack(fill='both', expand=True)
        cols = [c[0] for c in COLUMNS]
        self.tree = ttk.Treeview(table_frame, columns=cols, show='headings', selectmode='browse')
        for key, title, width in COLUMNS:
            self.tree.heading(key, text=title, command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=width, anchor='w')
        vsb = ttk.Scrollbar(table_frame, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')
        self.tree.tag_configure('err', foreground='#c0392b')
        self.tree.tag_configure('warn', foreground='#b8860b')
        self.tree.tag_configure('ok', foreground='#2e9e5b')
        if HAS_PIL:
            self.tree.bind('<Double-1>', self.preview_selected)

    def pick_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.folder = folder
            self.folder_lbl.config(text=folder)
            self.scan_btn.config(state='normal')

    def start_scan(self):
        self.scan_btn.config(state='disabled')
        for i in self.tree.get_children():
            self.tree.delete(i)
        self.all_rows = []
        self.row_by_item = {}
        self.progress['value'] = 0
        self.progress['maximum'] = 1
        self.status_lbl.config(text="Поиск файлов…")
        self.t0 = time.time()
        self.job = ScanJob(self.folder)
        self.job.start()
        self.after(50, self.poll_queue)

    def poll_queue(self):
        done_count = getattr(self, '_done_count', 0)
        total = getattr(self, '_total', None)
        processed_batch = 0
        try:
            while processed_batch < 300:
                kind, payload = self.job.result_queue.get_nowait()
                processed_batch += 1
                if kind == 'total':
                    total = payload
                    self._total = total
                    self.progress['maximum'] = max(total, 1)
                    self.status_lbl.config(text=f"Найдено файлов: {total}. Обработка…")
                elif kind == 'rows_batch':
                    for row in payload:
                        done_count += 1
                        self._done_count = done_count
                        self.all_rows.append(row)
                        self._insert_row(row)
                    self.progress['value'] = done_count
                elif kind == 'done':
                    dt = time.time() - self.t0
                    n = total or 0
                    rate = f", {n/dt:.0f} файлов/с" if dt > 0 and n else ""
                    self.status_lbl.config(text=f"Готово: {n} файлов за {dt:.2f} с{rate}.")
                    self.scan_btn.config(state='normal')
                    return
        except Exception:
            pass
        if total:
            self.status_lbl.config(text=f"Обработка {done_count} / {total}…")
        self.after(50, self.poll_queue)

    def _insert_row(self, r):
        if r.get('ok'):
            tag = 'warn' if r.get('ext_mismatch') else 'ok'
            status = r['note'] if r.get('ext_mismatch') else 'OK'
            wh = f"{r['width']} x {r['height']}"
            vals = (r['name'], r['format'], wh, r['dpi'], r['depth'], r['compression'], status)
        else:
            tag = 'err'
            vals = (r['name'], r.get('format', '?'), '—', '—', '—', '—', r.get('error', 'ошибка'))
        item = self.tree.insert('', 'end', values=vals, tags=(tag,))
        self.row_by_item[item] = r

    def apply_filter(self):
        q = self.search_var.get().lower()
        self.tree.delete(*self.tree.get_children())
        self.row_by_item.clear()
        for r in self.all_rows:
            if q in r['name'].lower():
                self._insert_row(r)

    def sort_by(self, key):
        idx = [c[0] for c in COLUMNS].index(key)
        items = [(self.tree.set(i, key), i) for i in self.tree.get_children('')]
        try:
            items.sort(key=lambda t: float(t[0].split(' ')[0]))
        except ValueError:
            items.sort(key=lambda t: t[0])
        for pos, (_, i) in enumerate(items):
            self.tree.move(i, '', pos)

    def preview_selected(self, _event):
        sel = self.tree.selection()
        if not sel:
            return
        row = self.row_by_item.get(sel[0])
        if not row or not row.get('ok'):
            return
        path = row['path']
        win = tk.Toplevel(self)
        win.title(os.path.basename(path))
        try:
            im = Image.open(path)
            im.thumbnail((400, 400))
            photo = ImageTk.PhotoImage(im)
            lbl = ttk.Label(win, image=photo)
            lbl.image = photo
            lbl.pack()
        except Exception as e:
            ttk.Label(win, text=f"Не удалось отрендерить превью: {e}").pack(padx=20, pady=20)


def main():
    App().mainloop()


if __name__ == '__main__':
    main()
