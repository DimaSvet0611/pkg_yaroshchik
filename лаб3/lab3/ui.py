import os
import sys
import time
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
from PIL import Image, ImageTk

from pixelbuffer import ImageBuffer
import filters
import thresholding
from histogram import calc_histogram, calc_stats

if getattr(sys, 'frozen', False):
    exe_dir = os.path.dirname(sys.executable)
    meipass_dir = getattr(sys, '_MEIPASS', exe_dir)
    if os.path.isdir(os.path.join(exe_dir, 'test_images')):
        BASE_DIR = exe_dir
    elif os.path.isdir(os.path.join(meipass_dir, 'test_images')):
        BASE_DIR = meipass_dir
    else:
        BASE_DIR = exe_dir
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

TEST_DIR = os.path.join(BASE_DIR, 'test_images')


class ImagePane(ttk.Frame):

    def __init__(self, master, title):
        super().__init__(master)
        self.title_var = tk.StringVar(value=title)
        ttk.Label(self, textvariable=self.title_var, font=('Segoe UI', 10, 'bold')).pack(anchor='w')

        self.canvas = tk.Canvas(self, bg='#242424', highlightthickness=0, width=380, height=320)
        self.canvas.pack(fill='both', expand=True)

        self.hist_canvas = tk.Canvas(self, height=110, bg='#fafafa', highlightthickness=1,
                                     highlightbackground='#ccc')
        self.hist_canvas.pack(fill='x', pady=(4, 0))

        self.arr = None
        self.hist = None
        self.stat_text = ''
        self._photo = None

        self.canvas.bind('<Configure>', lambda e: self.render())
        self.hist_canvas.bind('<Configure>', lambda e: self.draw_hist())

    def set_image(self, arr):
        self.arr = arr
        gray = arr if arr.ndim == 2 else ImageBuffer(arr).gray()
        self.hist = calc_histogram(gray)
        m, s, lo, hi = calc_stats(self.hist)
        self.stat_text = f"Среднее: {m:.1f}   СКО: {s:.1f}   Мин: {lo}   Макс: {hi}"
        self.render()
        self.draw_hist()

    def render(self):
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        self.canvas.delete('all')
        if self.arr is None or cw < 10 or ch < 10:
            return
        img = Image.fromarray(self.arr)
        scale = min(cw / img.width, ch / img.height, 1.0)
        nw, nh = max(1, int(img.width * scale)), max(1, int(img.height * scale))
        if scale < 1.0:
            img = img.resize((nw, nh), Image.BILINEAR)
        self._photo = ImageTk.PhotoImage(img)
        self.canvas.create_image(cw // 2, ch // 2, image=self._photo)

    def draw_hist(self):
        c = self.hist_canvas
        c.delete('all')
        w, h = c.winfo_width(), c.winfo_height()
        if self.hist is None or w < 20:
            return
        top = max(int(v) for v in self.hist) or 1
        base, pad = h - 16, 6
        bw = (w - 2 * pad) / 256.0
        for i in range(256):
            bh = (base - 14) * int(self.hist[i]) / top
            if bh > 0:
                x = pad + i * bw
                c.create_rectangle(x, base - bh, x + max(bw, 1), base, fill='#2b6cb0', outline='')
        c.create_line(pad, base, w - pad, base, fill='#999')
        c.create_text(pad, h - 2, text='0', anchor='sw', font=('Segoe UI', 8))
        c.create_text(w - pad, h - 2, text='255', anchor='se', font=('Segoe UI', 8))
        c.create_text(w // 2, 3, text=self.stat_text, anchor='n', font=('Segoe UI', 8), fill='#333')


class MainWindow(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("Лабораторная работа №3 — Вариант 12 (Многопоточная фильтрация и пороговая обработка)")
        self.geometry("1180x760")
        self.minsize(980, 620)

        self.buf = None
        self.res_buf = None
        self.busy = False

        self.operations = [
            ('gauss', "Сглаживание: фильтр Гаусса (многопоточный, 2×1D)"),
            ('box', "Сглаживание: усредняющий Box (многопоточный, 2×1D)"),
            ('niblack', "Локальный порог: метод Ниблэка (SAT)"),
            ('sauvola', "Локальный порог: метод Сауволы (SAT)"),
            ('bradley', "Адаптивный порог: метод Брэдли–Рота (SAT)"),
        ]

        self.op_desc = {
            'gauss': ("Фильтр Гаусса (многопоточная разделяемая свёртка 2×1D):\n"
                      "1. Разделяемость: 2D-свёртка K×K разбита на два одномерных прохода (по строкам, затем по столбцам). Сложность: O(K·N²).\n"
                      "2. Многопоточность: строки распределяются между всеми ядрами CPU через Numba prange; цветовые каналы обрабатываются параллельно в пуле потоков."),
            'box': ("Усредняющий фильтр (многопоточная разделяемая свёртка 2×1D):\n"
                    "1. Разделяемость: усреднение в окне K×K выполняется через два одномерных прохода 1×K.\n"
                    "2. Многопоточность: строки и цветовые каналы обрабатываются параллельно на всех ядрах процессора."),
            'niblack': ("Метод Ниблэка (локальный порог):\n"
                        "Порог: T(x,y) = m(x,y) + k · σ(x,y), где m — среднее, σ — СКО в окне.\n"
                        "Оптимизация: Интегральное изображение (SAT) позволяет находить m и σ за O(1) на пиксель."),
            'sauvola': ("Метод Сауволы (локальный порог):\n"
                        "Порог: T(x,y) = m · (1 + k · (σ/R - 1)), где R=128 (динамический диапазон).\n"
                        "Эффективно подавляет шумы на пустых полях документа. Расчет через SAT за O(1)."),
            'bradley': ("Метод Брэдли–Рота (адаптивный порог):\n"
                        "Порог: T(x,y) = m(x,y) · (1 - t / 100).\n"
                        "Пиксель считается объектом, если он темнее среднего по окну на t%. Не зависит от σ. Расчет через SAT за O(1).")
        }

        self._build_ui()
        self._load_default_image()

    def _build_ui(self):
        left = ttk.Frame(self, padding=10, width=320)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)

        right = ttk.Frame(self, padding=10)
        right.pack(side='left', fill='both', expand=True)

        grp_img = ttk.LabelFrame(left, text="Изображение", padding=8)
        grp_img.pack(fill='x', pady=(0, 8))

        ttk.Button(grp_img, text="Открыть файл…", command=self._open_file).pack(fill='x')

        test_files = self._get_test_files()
        self.cb_test = ttk.Combobox(grp_img, values=test_files, state='readonly')
        self.cb_test.set("— выберите тестовое изображение —")
        self.cb_test.pack(fill='x', pady=(6, 0))
        self.cb_test.bind('<<ComboboxSelected>>', self._select_test_image)

        self.lbl_info = ttk.Label(grp_img, text="Нет изображения", foreground="#555")
        self.lbl_info.pack(anchor='w', pady=(6, 0))

        grp_op = ttk.LabelFrame(left, text="Метод обработки", padding=8)
        grp_op.pack(fill='x', pady=(0, 8))

        self.cb_op = ttk.Combobox(grp_op, values=[t[1] for t in self.operations], state='readonly')
        self.cb_op.current(0)
        self.cb_op.pack(fill='x')
        self.cb_op.bind('<<ComboboxSelected>>', lambda e: self._on_op_changed())

        self.grp_params = ttk.LabelFrame(left, text="Параметры", padding=8)
        self.grp_params.pack(fill='x', pady=(0, 8))

        self.var_radius = tk.IntVar(value=3)
        fr_r = ttk.Frame(self.grp_params)
        fr_r.pack(fill='x', pady=2)
        ttk.Label(fr_r, text="Радиус r:", width=10).pack(side='left')
        self.lbl_r_val = ttk.Label(fr_r, text="3 (7×7)", width=8)
        self.lbl_r_val.pack(side='right')
        sc_r = ttk.Scale(fr_r, from_=1, to=40, variable=self.var_radius, command=lambda v: self._update_radius_label())
        sc_r.pack(side='left', fill='x', expand=True)

        fr_edge = ttk.Frame(self.grp_params)
        fr_edge.pack(fill='x', pady=4)
        ttk.Label(fr_edge, text="Края:", width=10).pack(side='left')
        self.var_edge = tk.StringVar(value='reflect')
        cb_edge = ttk.Combobox(fr_edge, values=["Reflect (зеркало)", "Clamp (повтор края)"], state='readonly')
        cb_edge.current(0)
        cb_edge.pack(side='left', fill='x', expand=True)
        cb_edge.bind('<<ComboboxSelected>>', lambda e: self.var_edge.set('reflect' if 'Reflect' in cb_edge.get() else 'clamp'))

        self.fr_sigma = ttk.Frame(self.grp_params)
        self.var_sigma = tk.DoubleVar(value=1.4)
        self.var_sigma_auto = tk.BooleanVar(value=True)
        ttk.Label(self.fr_sigma, text="Сигма σ:", width=10).pack(side='left')
        self.sc_sigma = ttk.Scale(self.fr_sigma, from_=0.3, to=10.0, variable=self.var_sigma)
        self.sc_sigma.pack(side='left', fill='x', expand=True)
        self.chk_auto = ttk.Checkbutton(self.fr_sigma, text="авто", variable=self.var_sigma_auto, command=self._toggle_auto_sigma)
        self.chk_auto.pack(side='right', padx=(4, 0))

        self.fr_k = ttk.Frame(self.grp_params)
        self.var_k = tk.DoubleVar(value=-0.2)
        self.lbl_k_title = ttk.Label(self.fr_k, text="k:", width=10)
        self.lbl_k_title.pack(side='left')
        self.lbl_k_val = ttk.Label(self.fr_k, text="-0.20", width=6)
        self.lbl_k_val.pack(side='right')
        self.sc_k = ttk.Scale(self.fr_k, from_=-1.0, to=1.0, variable=self.var_k,
                              command=lambda v: self.lbl_k_val.config(text=f"{self.var_k.get():.2f}"))
        self.sc_k.pack(side='left', fill='x', expand=True)

        self.fr_R = ttk.Frame(self.grp_params)
        self.var_R = tk.DoubleVar(value=128.0)
        ttk.Label(self.fr_R, text="R:", width=10).pack(side='left')
        self.lbl_R_val = ttk.Label(self.fr_R, text="128", width=6)
        self.lbl_R_val.pack(side='right')
        self.sc_R = ttk.Scale(self.fr_R, from_=1.0, to=255.0, variable=self.var_R,
                              command=lambda v: self.lbl_R_val.config(text=f"{int(self.var_R.get())}"))
        self.sc_R.pack(side='left', fill='x', expand=True)

        self.fr_t = ttk.Frame(self.grp_params)
        self.var_t = tk.DoubleVar(value=15.0)
        ttk.Label(self.fr_t, text="t (%):", width=10).pack(side='left')
        self.lbl_t_val = ttk.Label(self.fr_t, text="15%", width=6)
        self.lbl_t_val.pack(side='right')
        self.sc_t = ttk.Scale(self.fr_t, from_=1.0, to=50.0, variable=self.var_t,
                              command=lambda v: self.lbl_t_val.config(text=f"{int(self.var_t.get())}%"))
        self.sc_t.pack(side='left', fill='x', expand=True)

        fr_btn = ttk.Frame(left)
        fr_btn.pack(fill='x', pady=6)
        self.btn_apply = ttk.Button(fr_btn, text="Применить", command=self._apply_async)
        self.btn_apply.pack(fill='x')
        self.btn_save = ttk.Button(fr_btn, text="Сохранить результат…", command=self._save_result)
        self.btn_save.pack(fill='x', pady=(4, 0))

        grp_desc = ttk.LabelFrame(left, text="О методе", padding=6)
        grp_desc.pack(fill='both', expand=True)
        self.txt_desc = tk.Text(grp_desc, wrap='word', height=8, font=('Segoe UI', 8),
                                bg=self.cget('bg'), relief='flat')
        self.txt_desc.pack(fill='both', expand=True)

        panes = ttk.Frame(right)
        panes.pack(fill='both', expand=True)
        panes.columnconfigure((0, 1), weight=1, uniform='p')
        panes.rowconfigure(0, weight=1)

        self.pane_before = ImagePane(panes, "До (исходное)")
        self.pane_before.grid(row=0, column=0, sticky='nsew', padx=(0, 6))

        self.pane_after = ImagePane(panes, "После (результат)")
        self.pane_after.grid(row=0, column=1, sticky='nsew', padx=(6, 0))

        self.status_var = tk.StringVar(value="Готово к работе")
        ttk.Label(right, textvariable=self.status_var, relief='sunken', anchor='w', padding=4).pack(fill='x', pady=(6, 0))

        self._on_op_changed()

    def _update_radius_label(self):
        r = self.var_radius.get()
        size = 2 * r + 1
        self.lbl_r_val.config(text=f"{r} ({size}×{size})")

    def _toggle_auto_sigma(self):
        if self.var_sigma_auto.get():
            self.sc_sigma.config(state='disabled')
        else:
            self.sc_sigma.config(state='normal')

    def _on_op_changed(self):
        idx = self.cb_op.current()
        op_key = self.operations[idx][0]

        self.fr_sigma.pack_forget()
        self.fr_k.pack_forget()
        self.fr_R.pack_forget()
        self.fr_t.pack_forget()

        if op_key == 'gauss':
            self.fr_sigma.pack(fill='x', pady=2)
            self._toggle_auto_sigma()
        elif op_key == 'niblack':
            self.lbl_k_title.config(text="k (отриц.):")
            self.sc_k.config(from_=-1.0, to=0.0)
            self.var_k.set(-0.2)
            self.lbl_k_val.config(text="-0.20")
            self.fr_k.pack(fill='x', pady=2)
        elif op_key == 'sauvola':
            self.lbl_k_title.config(text="k:")
            self.sc_k.config(from_=0.0, to=1.0)
            self.var_k.set(0.34)
            self.lbl_k_val.config(text="0.34")
            self.fr_k.pack(fill='x', pady=2)
            self.fr_R.pack(fill='x', pady=2)
        elif op_key == 'bradley':
            self.fr_t.pack(fill='x', pady=2)

        self.txt_desc.config(state='normal')
        self.txt_desc.delete('1.0', 'end')
        self.txt_desc.insert('1.0', self.op_desc[op_key])
        self.txt_desc.config(state='disabled')

    def _get_test_files(self):
        if not os.path.isdir(TEST_DIR):
            return []
        return sorted([f for f in os.listdir(TEST_DIR) if f.lower().endswith(('.png', '.jpg'))])

    def _select_test_image(self, _event=None):
        filename = self.cb_test.get()
        path = os.path.join(TEST_DIR, filename)
        if os.path.exists(path):
            self._load_image(path)

    def _open_file(self):
        path = filedialog.askopenfilename(filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp *.tif")])
        if path:
            self._load_image(path)

    def _load_image(self, path):
        try:
            self.buf = ImageBuffer.from_file(path)
            self.res_buf = None
            name = os.path.basename(path)
            channels_text = "цветное" if self.buf.channel_count == 3 else "серое"
            self.lbl_info.config(text=f"{name}\nРазмер: {self.buf.width}×{self.buf.height} px ({channels_text})")
            self.pane_before.set_image(self.buf.data)
            self.pane_after.arr = None
            self.pane_after.hist = None
            self.pane_after.render()
            self.pane_after.draw_hist()
            self.status_var.set(f"Загружено: {name}. Выберите параметры и нажмите «Применить».")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось открыть файл:\n{e}")

    def _load_default_image(self):
        tests = self._get_test_files()
        if tests:
            self.cb_test.set(tests[0])
            self._load_image(os.path.join(TEST_DIR, tests[0]))

    def _apply_async(self):
        if self.buf is None or self.busy:
            return
        self.busy = True
        self.btn_apply.config(state='disabled')
        self.status_var.set("Обработка...")

        def worker():
            t0 = time.perf_counter()
            idx = self.cb_op.current()
            op_key = self.operations[idx][0]
            r = self.var_radius.get()
            edge = self.var_edge.get()

            try:
                if op_key in ('gauss', 'box'):
                    size = 2 * r + 1
                    sigma = filters.auto_sigma(size) if self.var_sigma_auto.get() else self.var_sigma.get()
                    res = filters.smooth_image(self.buf, op_key, r, sigma, edge)
                else:
                    k = self.var_k.get()
                    R = self.var_R.get()
                    t = self.var_t.get()
                    res = thresholding.apply_threshold(self.buf, op_key, r, edge, k=k, R=R, t=t)

                dt = (time.perf_counter() - t0) * 1000.0

                def update_ui():
                    self.res_buf = res
                    self.pane_after.set_image(res.data)
                    self.status_var.set(f"Выполнено: {self.operations[idx][1]} | Окно: {2 * r + 1}×{2 * r + 1} | Время: {dt:.1f} мс")
                    self.busy = False
                    self.btn_apply.config(state='normal')

                self.after(0, update_ui)
            except Exception as e:
                def show_err():
                    messagebox.showerror("Ошибка обработки", str(e))
                    self.status_var.set("Ошибка при обработке")
                    self.busy = False
                    self.btn_apply.config(state='normal')
                self.after(0, show_err)

        threading.Thread(target=worker, daemon=True).start()

    def _save_result(self):
        if self.res_buf is None:
            messagebox.showinfo("Сохранение", "Сначала примените обработку.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG Image", "*.png")])
        if path:
            self.res_buf.save(path)
            self.status_var.set(f"Сохранено в {path}")


if __name__ == '__main__':
    MainWindow().mainloop()