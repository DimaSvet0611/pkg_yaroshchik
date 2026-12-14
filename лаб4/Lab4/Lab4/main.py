# Лабораторная работа 4. Базовые растровые алгоритмы
import math
import threading
import tkinter as tk
from tkinter import ttk, messagebox

import raster
import tests
from raster import Grid

# название -> (тип параметров, функция)
ALGOS = {
    "Пошаговый (отрезок)": ("line", raster.step_line),
    "ЦДА (отрезок)": ("line", raster.dda_line),
    "Брезенхем (отрезок)": ("line", raster.bresenham_line),
    "Ву (сглаженный отрезок)": ("line", raster.wu_line),
    "Кастл-Питвей (отрезок)": ("line", raster.cp_line),
    "Брезенхем (окружность)": ("circle", raster.bresenham_circle),
    "Кастл-Питвей (эллипс)": ("ellipse", raster.cp_ellipse),
}
PARAMS = {"line": [("x0", -8), ("y0", -3), ("x1", 11), ("y1", 7)],
          "circle": [("cx", 0), ("cy", 0), ("r", 10)],
          "ellipse": [("cx", 0), ("cy", 0), ("a", 14), ("b", 8)]}
CHARTS = {  # название: (ключ, подпись оси X)
    "Время от числа отрезков": ("lines_vs_count", "число отрезков"),
    "Время от длины отрезков": ("lines_vs_length", "длина, px"),
    "Время от числа окружностей": ("circles_vs_count", "число окружностей"),
    "Время от радиуса окружности": ("circles_vs_radius", "радиус, px")}
COLORS = ["#1f77b4", "#d62728", "#2ca02c", "#9467bd", "#ff7f0e"]
HELP = ("Целая координата (x, y) - это центр ячейки. Ячейка занимает квадрат "
        "[x-0.5; x+0.5] x [y-0.5; y+0.5], поэтому линии сетки идут по полуцелым значениям, "
        "а оси и подписи - через центры ячеек (точки). Ось X вправо, ось Y вверх.")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ЛР 4. Растровые алгоритмы")
        self.geometry("1100x700")
        self.grid_obj = Grid(121, 121)
        self.scale = 18.0
        self.cx = self.cy = 0.0
        self.shape = []          # идеальная фигура (список точек)
        self.result = None
        self.drag = None

        left = ttk.Frame(self, padding=8)
        left.pack(side="left", fill="y")
        self.algo = tk.StringVar(value="Брезенхем (отрезок)")
        cb = ttk.Combobox(left, textvariable=self.algo, values=list(ALGOS), state="readonly", width=28)
        cb.pack(fill="x")
        cb.bind("<<ComboboxSelected>>", lambda e: self.show_params())
        self.pframe = ttk.Frame(left)
        self.pframe.pack(fill="x", pady=6)
        self.vars = {}
        ttk.Button(left, text="Построить", command=self.draw).pack(fill="x")
        ttk.Button(left, text="Очистить", command=self.clear).pack(fill="x", pady=3)
        self.accum = tk.BooleanVar()
        ttk.Checkbutton(left, text="Накапливать", variable=self.accum).pack(anchor="w")
        self.opt = {}
        for name, text in (("grid", "Сетка"), ("axes", "Оси"), ("labels", "Подписи"),
                           ("centers", "Центры ячеек"), ("values", "Интенсивность"),
                           ("ideal", "Идеальная фигура")):
            self.opt[name] = tk.BooleanVar(value=name != "values")
            ttk.Checkbutton(left, text=text, variable=self.opt[name], command=self.redraw).pack(anchor="w")
        ttk.Label(left, text="Масштаб (колесо мыши)").pack(anchor="w", pady=(8, 0))
        self.zoom = tk.DoubleVar(value=self.scale)
        ttk.Scale(left, from_=4, to=60, variable=self.zoom,
                  command=lambda v: self.set_scale(float(v))).pack(fill="x")
        ttk.Label(left, text=HELP, wraplength=230, justify="left").pack(anchor="w", pady=8)

        nb = ttk.Notebook(self)
        nb.pack(side="left", fill="both", expand=True)
        t1, t2, t3, t4 = ttk.Frame(nb), ttk.Frame(nb), ttk.Frame(nb), ttk.Frame(nb)
        nb.add(t1, text="Растр")
        nb.add(t2, text="Пиксели")
        nb.add(t3, text="Бенчмарк")
        nb.add(t4, text="Тесты")
        self.cv = tk.Canvas(t1, bg="white")
        self.cv.pack(fill="both", expand=True)
        self.status = tk.StringVar()
        ttk.Label(t1, textvariable=self.status).pack(fill="x")
        self.cv.bind("<Configure>", lambda e: self.redraw())
        self.cv.bind("<MouseWheel>", lambda e: self.set_scale(self.scale * (1.15 if e.delta > 0 else 1 / 1.15)))
        self.cv.bind("<Button-4>", lambda e: self.set_scale(self.scale * 1.15))
        self.cv.bind("<Button-5>", lambda e: self.set_scale(self.scale / 1.15))
        self.cv.bind("<ButtonPress-1>", lambda e: setattr(self, "drag", (e.x, e.y, self.cx, self.cy)))
        self.cv.bind("<B1-Motion>", self.on_drag)
        self.cv.bind("<Motion>", self.on_move)
        self.pix = tk.Text(t2, font=("Consolas", 10))
        self.pix.pack(fill="both", expand=True)
        self.build_bench(t3)
        ttk.Button(t4, text="Запустить тесты", command=self.run_tests).pack(anchor="w", padx=6, pady=6)
        self.tout = tk.Text(t4, font=("Consolas", 9))
        self.tout.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.show_params()

    # ---- параметры
    def show_params(self):
        for w in self.pframe.winfo_children():
            w.destroy()
        self.vars = {}
        for i, (name, val) in enumerate(PARAMS[ALGOS[self.algo.get()][0]]):
            ttk.Label(self.pframe, text=name).grid(row=i // 2, column=(i % 2) * 2, padx=2)
            self.vars[name] = tk.StringVar(value=str(val))
            ttk.Entry(self.pframe, textvariable=self.vars[name], width=6).grid(row=i // 2, column=(i % 2) * 2 + 1)
        self.clear()
        self.draw()

    def clear(self):
        self.grid_obj.clear()
        self.shape = []
        self.redraw()

    def draw(self):
        kind, fn = ALGOS[self.algo.get()]
        try:
            p = [int(self.vars[n].get()) for n, _ in PARAMS[kind]]
        except ValueError:
            messagebox.showerror("Ошибка", "Параметры должны быть целыми числами")
            return
        if kind != "line" and min(p[2:]) < 0:
            messagebox.showerror("Ошибка", "Радиус и полуоси не могут быть отрицательными")
            return
        if not self.accum.get():
            self.clear()
        fn(*p, self.grid_obj)
        if kind == "line":
            self.shape.append([(p[0], p[1]), (p[2], p[3])])
        else:
            a, b = (p[2], p[2]) if kind == "circle" else (p[2], p[3])
            self.shape.append([(p[0] + a * math.cos(t * math.pi / 90), p[1] + b * math.sin(t * math.pi / 90))
                               for t in range(181)])
        self.pix.delete("1.0", "end")
        pts = self.grid_obj.lit()
        self.pix.insert("1.0", f"Закрашено ячеек: {len(pts)}\n\n" +
                        "\n".join(f"({x}, {y})  I = {v:.3f}" for x, y, v in pts))
        self.redraw()

    # ---- отрисовка растра: читаем массив и рисуем увеличенные квадраты
    def to_screen(self, x, y):
        return (self.cv.winfo_width() / 2 + (x - self.cx) * self.scale,
                self.cv.winfo_height() / 2 - (y - self.cy) * self.scale)

    def redraw(self):
        c, g, s = self.cv, self.grid_obj, self.scale
        c.delete("all")
        W, H = c.winfo_width(), c.winfo_height()
        # границы растра в координатах экрана
        x0, y1 = self.to_screen(-g.ox - 0.5, g.h - g.oy - 0.5)
        x1, y0 = self.to_screen(g.w - g.ox - 0.5, -g.oy - 0.5)
        c.create_rectangle(x0, y1, x1, y0, fill="white", outline="#555")
        for x, y, v in g.lit():
            px, py = self.to_screen(x, y)
            k = round(255 - v * 200)
            c.create_rectangle(px - s / 2, py - s / 2, px + s / 2, py + s / 2,
                               fill="#%02x%02x%02x" % (k, k + 30 if k < 225 else 255, 255), outline="")
            if self.opt["values"].get() and s >= 30:
                c.create_text(px, py, text=f"{v:.2f}", font=("Arial", 8))
        lo_x, hi_x = math.floor(self.cx - W / s / 2) - 1, math.ceil(self.cx + W / s / 2) + 1
        lo_y, hi_y = math.floor(self.cy - H / s / 2) - 1, math.ceil(self.cy + H / s / 2) + 1
        lo_x, hi_x = max(lo_x, -g.ox), min(hi_x, g.w - g.ox - 1)
        lo_y, hi_y = max(lo_y, -g.oy), min(hi_y, g.h - g.oy - 1)
        if self.opt["grid"].get() and s >= 5:
            for i in range(lo_x, hi_x + 2):
                px = self.to_screen(i - 0.5, 0)[0]
                c.create_line(px, max(0, y1), px, min(H, y0), fill="#d0d4da")
            for j in range(lo_y, hi_y + 2):
                py = self.to_screen(0, j - 0.5)[1]
                c.create_line(max(0, x0), py, min(W, x1), py, fill="#d0d4da")
        if self.opt["centers"].get() and s >= 12:
            for i in range(lo_x, hi_x + 1):
                for j in range(lo_y, hi_y + 1):
                    px, py = self.to_screen(i, j)
                    c.create_oval(px - 1, py - 1, px + 1, py + 1, fill="#999", outline="")
        if self.opt["ideal"].get():
            for poly in self.shape:
                for a, b in zip(poly, poly[1:]):
                    c.create_line(*self.to_screen(*a), *self.to_screen(*b), fill="#f39c12", width=2)
        ax, ay = self.to_screen(0, 0)
        if self.opt["axes"].get():
            c.create_line(max(0, x0), ay, min(W, x1), ay, fill="#c0392b", width=2)
            c.create_line(ax, max(0, y1), ax, min(H, y0), fill="#1e8449", width=2)
            c.create_text(min(W, x1) - 8, ay - 8, text="X", fill="#c0392b")
            c.create_text(ax + 8, max(0, y1) + 8, text="Y", fill="#1e8449")
        if self.opt["labels"].get():
            step = next(k for k in (1, 2, 5, 10, 20, 50, 100) if k * s >= 34)
            for i in range(lo_x, hi_x + 1):
                if i % step == 0:
                    c.create_text(self.to_screen(i, 0)[0], min(max(ay, 0), H - 14) + 9, text=str(i), font=("Arial", 8))
            for j in range(lo_y, hi_y + 1):
                if j % step == 0 and j != 0:
                    c.create_text(min(max(ax, 12), W - 4) - 9, self.to_screen(0, j)[1], text=str(j), font=("Arial", 8))

    def set_scale(self, v):
        self.scale = max(4.0, min(60.0, v))
        self.zoom.set(self.scale)
        self.redraw()

    def on_drag(self, e):
        if self.drag:
            x, y, cx, cy = self.drag
            self.cx = cx - (e.x - x) / self.scale
            self.cy = cy + (e.y - y) / self.scale
            self.redraw()

    def on_move(self, e):
        x = math.floor((e.x - self.cv.winfo_width() / 2) / self.scale + self.cx + 0.5)
        y = math.floor(-(e.y - self.cv.winfo_height() / 2) / self.scale + self.cy + 0.5)
        g = self.grid_obj
        self.status.set(f"ячейка ({x}, {y}); столбец {x + g.ox}, строка {y + g.oy}; интенсивность {g.get(x, y):.3f}")

    def run_tests(self):
        text, ok = tests.run()
        self.tout.delete("1.0", "end")
        self.tout.insert("1.0", text)

    # ---- бенчмарк
    def build_bench(self, p):
        top = ttk.Frame(p, padding=6)
        top.pack(fill="x")
        self.n_lines, self.n_circles = tk.StringVar(value="100000"), tk.StringVar(value="50000")
        ttk.Label(top, text="Отрезков:").pack(side="left")
        ttk.Entry(top, textvariable=self.n_lines, width=8).pack(side="left", padx=4)
        ttk.Label(top, text="Окружностей:").pack(side="left")
        ttk.Entry(top, textvariable=self.n_circles, width=8).pack(side="left", padx=4)
        self.rep = tk.StringVar(value="1")
        ttk.Label(top, text="Повторов:").pack(side="left")
        ttk.Entry(top, textvariable=self.rep, width=3).pack(side="left", padx=4)
        self.run_btn = ttk.Button(top, text="Запустить", command=self.run_bench)
        self.run_btn.pack(side="left", padx=6)
        self.bar = ttk.Progressbar(top, maximum=1, length=200)
        self.bar.pack(side="left")
        self.chart_name = tk.StringVar(value=list(CHARTS)[0])
        ch = ttk.Combobox(p, textvariable=self.chart_name, values=list(CHARTS), state="readonly", width=30)
        ch.pack(anchor="w", padx=6)
        ch.bind("<<ComboboxSelected>>", lambda e: self.chart())
        self.bcv = tk.Canvas(p, bg="white", height=320)
        self.bcv.pack(fill="x", padx=6, pady=4)
        self.btxt = tk.Text(p, height=10, font=("Consolas", 10))
        self.btxt.pack(fill="both", expand=True, padx=6)
        self.bench = None
        self.progress = (0, "")

    def run_bench(self):
        try:
            nl, nc = int(self.n_lines.get()), int(self.n_circles.get())
            reps = max(1, int(self.rep.get()))
        except ValueError:
            return
        self.bench = None
        self.run_btn.config(state="disabled")
        self.btxt.delete("1.0", "end")

        def work():
            self.bench = raster.run_benchmark(nl, nc, lambda t, f: setattr(self, "progress", (f, t)), 6, reps)

        threading.Thread(target=work, daemon=True).start()
        self.after(200, self.poll)

    def poll(self):
        if self.bench is None:
            self.bar["value"] = self.progress[0]
            self.after(200, self.poll)
            return
        self.bar["value"] = 1
        self.run_btn.config(state="normal")
        rows = ["%-28s %-11s %9s %12s %12s %14s" % ("Алгоритм", "Примитив", "N", "Время, мс", "нс/пиксель", "set_pixel")]
        for name, kind, n, ns, px in self.bench["summary"]:
            rows.append("%-28s %-11s %9d %12.1f %12.1f %14d" % (name, kind, n, ns / 1e6, ns / px, px))
        rows.append("\nОктанты 0..7: " + ", ".join(map(str, self.bench["octants"])))
        rows.append("Время измерено time.perf_counter_ns() (минимум из повторов, без интерфейса).")
        self.btxt.insert("1.0", "\n".join(rows))
        self.chart()

    def chart(self):
        if not self.bench:
            return
        key, xlabel = CHARTS[self.chart_name.get()]
        series = self.bench["series"][key]
        c = self.bcv
        c.delete("all")
        W, H = max(c.winfo_width(), 400), 320
        L, R, T, B = 60, 20, 15, 40
        series = {n: [(x, y / 1e6) for x, y in pts] for n, pts in series.items()}
        xs = [p[0] for s in series.values() for p in s]
        ys = [p[1] for s in series.values() for p in s]
        xm, ym = max(xs), max(ys) * 1.05
        mx = lambda x: L + x / xm * (W - L - R)
        my = lambda y: H - B - y / ym * (H - T - B)
        c.create_line(L, T, L, H - B, W - R, H - B)
        for i in range(6):
            c.create_text(L - 6, my(ym * i / 5), text="%.2f" % (ym * i / 5), anchor="e", font=("Arial", 8))
            c.create_text(mx(xm * i / 5), H - B + 10, text="%d" % (xm * i / 5), font=("Arial", 8))
        c.create_text(W / 2, H - 8, text=xlabel + "  (по вертикали - время, мс)")
        for i, (name, pts) in enumerate(series.items()):
            col = COLORS[i % len(COLORS)]
            for a, b in zip(pts, pts[1:]):
                c.create_line(mx(a[0]), my(a[1]), mx(b[0]), my(b[1]), fill=col, width=2)
            c.create_line(L + 10, T + 8 + i * 14, L + 30, T + 8 + i * 14, fill=col, width=3)
            c.create_text(L + 36, T + 8 + i * 14, text=name, anchor="w", font=("Arial", 8))


if __name__ == "__main__":
    App().mainloop()
