import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import csv
from dataclasses import fields
from .models import Inputs
from .calculations import calculate, optimize

try:
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    HAS_MPL = True
except Exception:
    HAS_MPL = False

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Модель синтетической нефти — академическая версия 1.0")
        self.geometry("1180x820")
        self.minsize(980, 680)
        self.vars = {}
        self.last_result = None
        self.last_inputs = None
        self.optimization_rows = []
        self._build()

    def _build(self):
        style = ttk.Style(self)
        try: style.theme_use("clam")
        except Exception: pass
        header = ttk.Frame(self, padding=(12, 10))
        header.pack(fill="x")
        ttk.Label(header, text="МОДЕЛЬ ПОЛУЧЕНИЯ СИНТЕТИЧЕСКОЙ НЕФТИ",
                  font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(header, text="Стационарная материально-энергетическая модель • академический прототип 1.0",
                  foreground="#555").pack(anchor="w", pady=(3,0))

        toolbar = ttk.Frame(self, padding=(12, 0, 12, 8))
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Загрузить пример из документа", command=self.load_example).pack(side="left", padx=(0,6))
        ttk.Button(toolbar, text="Рассчитать", command=self.run_calculation).pack(side="left", padx=6)
        ttk.Button(toolbar, text="Оптимизировать r", command=self.run_optimization).pack(side="left", padx=6)
        ttk.Button(toolbar, text="Экспорт CSV", command=self.export_csv).pack(side="left", padx=6)

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=12, pady=(0,10))
        self.input_tab = ttk.Frame(self.nb)
        self.result_tab = ttk.Frame(self.nb)
        self.chart_tab = ttk.Frame(self.nb)
        self.nb.add(self.input_tab, text="Исходные данные")
        self.nb.add(self.result_tab, text="Результаты")
        self.nb.add(self.chart_tab, text="Графики")

        self._build_inputs()
        self._build_results()
        self._build_charts()
        self.status = tk.StringVar(value="Готово. Загрузите демонстрационный пример или введите свои данные.")
        ttk.Label(self, textvariable=self.status, relief="sunken", anchor="w", padding=5).pack(fill="x", side="bottom")

    def _build_inputs(self):
        canvas = tk.Canvas(self.input_tab, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.input_tab, orient="vertical", command=canvas.yview)
        body = ttk.Frame(canvas, padding=10)
        body.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0,0), window=body, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True); scrollbar.pack(side="right", fill="y")

        groups = [
            ("Свежий синтез-газ, кмоль/ч", [
                ("F_CO0","CO"),("F_H20","H₂"),("F_CH40","CH₄"),("F_CO20","CO₂")]),
            ("Реактор Фишера — Тропша", [
                ("X_CO","Конверсия CO"),("S_L","Селективность жидкого продукта S_L"),
                ("S_G","Селективность CH₄ S_G"),("S_CO2","Селективность CO₂ S_CO₂"),
                ("r","Доля рециркуляции r"),("a","Параметр формулы CHₐ")]),
            ("Сушка биомассы", [
                ("biomass_wet","Влажная биомасса, кг/ч"),("x_in","Входная влажность"),
                ("x_out","Выходная влажность"),("T_in","Начальная температура, °C"),
                ("T_ev","Температура испарения, °C"),("T_v","Температура пара, °C"),
                ("T_d","Температура сухого материала, °C"),("cp_w","cp воды, кДж/(кг·К)"),
                ("cp_v","cp пара, кДж/(кг·К)"),("latent","Теплота парообразования, кДж/кг"),
                ("cp_b","cp биомассы, кДж/(кг·К)")]),
            ("Использование продувочного газа и оптимизация", [
                ("eta_comb","Эффективность сжигания"),("eta_transfer","Эффективность передачи тепла"),
                ("b","Доля продувки на сжигание"),("min_liquid","Минимальный жидкий продукт, кг/ч"),
                ("r_max","Максимальная рециркуляция для оптимизации")])
        ]
        for title, items in groups:
            lf = ttk.LabelFrame(body, text=title, padding=10)
            lf.pack(fill="x", pady=6)
            for idx, (key, label) in enumerate(items):
                row, col = divmod(idx, 2)
                cell = ttk.Frame(lf)
                cell.grid(row=row, column=col, sticky="ew", padx=8, pady=4)
                lf.columnconfigure(col, weight=1)
                ttk.Label(cell, text=label, width=31).pack(side="left")
                var = tk.StringVar()
                self.vars[key] = var
                ttk.Entry(cell, textvariable=var, width=13).pack(side="right")

    def _build_results(self):
        frame = ttk.Frame(self.result_tab, padding=10)
        frame.pack(fill="both", expand=True)
        self.summary = tk.Text(frame, wrap="word", font=("Consolas", 10), height=12)
        self.summary.pack(fill="both", expand=True)
        self.summary.insert("1.0", "Здесь появятся результаты расчёта.\n")
        self.summary.configure(state="disabled")

    def _build_charts(self):
        frame = ttk.Frame(self.chart_tab, padding=10)
        frame.pack(fill="both", expand=True)
        self.chart_frame = frame
        self.chart_label = ttk.Label(frame, text="Выполните оптимизацию, чтобы построить графики зависимости показателей от r.")
        self.chart_label.pack(anchor="w")
        self.canvas_widget = None

    def load_example(self):
        p = Inputs()
        for key, var in self.vars.items():
            var.set(str(getattr(p, key)))
        self.status.set("Загружены условные исходные данные из демонстрационного примера документа.")

    def get_inputs(self):
        defaults = Inputs()
        values = {}
        for f in fields(Inputs):
            raw = self.vars[f.name].get().strip()
            if not raw:
                values[f.name] = getattr(defaults, f.name)
            else:
                try: values[f.name] = float(raw.replace(",", "."))
                except ValueError: raise ValueError(f"Поле «{f.name}» должно содержать число.")
        return Inputs(**values)

    def run_calculation(self):
        try:
            p = self.get_inputs()
            res = calculate(p)
            self.last_inputs, self.last_result = p, res
            self.show_result(p, res)
            self.nb.select(self.result_tab)
            self.status.set("Расчёт выполнен. Проверьте предупреждения и балансовые невязки.")
        except Exception as e:
            messagebox.showerror("Ошибка расчёта", str(e))
            self.status.set("Расчёт не выполнен.")

    def show_result(self, p, r):
        lines = [
            "РЕЗУЛЬТАТЫ МАТЕРИАЛЬНОГО БАЛАНСА",
            f"CO на входе реактора:              {r['F_CO_in']:.4f} кмоль/ч",
            f"Прореагировавший CO:                {r['F_CO_react']:.4f} кмоль/ч",
            f"CO в продувке:                      {r['F_CO_purge']:.4f} кмоль/ч",
            f"H₂ на входе реактора:               {r['F_H2_in']:.4f} кмоль/ч",
            f"H₂ на выходе реактора:              {r['F_H2_out']:.4f} кмоль/ч",
            f"H₂ в продувке:                      {r['F_H2_purge']:.4f} кмоль/ч",
            f"CH₄ образовано / продувка:           {r['F_CH4_gen']:.4f} / {r['F_CH4_purge']:.4f} кмоль/ч",
            f"CO₂ образовано / продувка:           {r['F_CO2_gen']:.4f} / {r['F_CO2_purge']:.4f} кмоль/ч",
            "",
            "ПРОИЗВОДИТЕЛЬНОСТЬ И ЭНЕРГЕТИКА",
            f"Условный жидкий продукт:             {r['m_liquid']:.4f} кг/ч",
            f"Испаряемая вода:                     {r['m_evap']:.4f} кг/ч",
            f"Тепловая потребность сушки:          {r['Q_dry']:.4f} МДж/ч",
            f"Потенциал продувочного газа:         {r['Q_gas']:.4f} МДж/ч",
            f"Полезное возвращённое тепло:         {r['Q_recovered']:.4f} МДж/ч",
            f"Внешняя тепловая энергия:            {r['Q_external']:.4f} МДж/ч",
            f"Требуемая доля газа b_required:      {r['b_required']:.6f}",
            f"Покрытие сушки теплом:               {r['K_heat']*100:.2f} %",
            f"Удельные внешние затраты:            {r['q_external']:.6f} МДж/кг",
            "",
            "ПРОВЕРКА БАЛАНСОВ (невязка должна быть близка к нулю)"
        ]
        for name, value in r["balances"].items():
            lines.append(f"{name}: {value:.3e}")
        if r["h"] < 0:
            lines += ["", "ПРЕДУПРЕЖДЕНИЕ: расчётное h отрицательно — модель показывает чистое образование H₂."]
        if r["b_required"] > 1:
            lines += ["", "ПРЕДУПРЕЖДЕНИЕ: энергии всего продувочного газа недостаточно для полного покрытия сушки."]
        lines += ["", "Примечание: модель упрощённая, демонстрационные параметры не являются проектными данными."]
        self.summary.configure(state="normal")
        self.summary.delete("1.0", "end")
        self.summary.insert("1.0", "\n".join(lines))
        self.summary.configure(state="disabled")

    def run_optimization(self):
        try:
            p = self.get_inputs()
            best, rows = optimize(p)
            self.optimization_rows = rows
            self.last_inputs = p
            self.last_result = best
            self.show_result(p, best)
            self.nb.select(self.chart_tab)
            self.draw_charts(rows)
            messagebox.showinfo("Оптимизация завершена",
                f"Лучший найденный режим:\nr = {best['r']:.4f}\nb = {best['b']:.4f}\n"
                f"Удельные внешние затраты = {best['q_external']:.6f} МДж/кг\n"
                f"Производительность = {best['m_liquid']:.2f} кг/ч")
            self.status.set(f"Оптимизация завершена. Проверено допустимых режимов: {len(rows)}.")
        except Exception as e:
            messagebox.showerror("Ошибка оптимизации", str(e))

    def draw_charts(self, rows):
        if not HAS_MPL:
            self.chart_label.configure(text="Для графиков установите matplotlib: pip install matplotlib")
            return
        if self.canvas_widget:
            self.canvas_widget.get_tk_widget().destroy()
        self.chart_label.configure(text="Зависимость показателей от доли рециркуляции r")
        fig = Figure(figsize=(9, 6), dpi=100)
        ax1 = fig.add_subplot(211)
        ax1.plot([x["r"] for x in rows], [x["m_liquid"] for x in rows], label="Жидкий продукт, кг/ч")
        ax1.set_xlabel("Доля рециркуляции r"); ax1.set_ylabel("кг/ч"); ax1.grid(True); ax1.legend()
        ax2 = fig.add_subplot(212)
        ax2.plot([x["r"] for x in rows], [x["q_external"] for x in rows], label="Удельные внешние затраты")
        ax2.set_xlabel("Доля рециркуляции r"); ax2.set_ylabel("МДж/кг"); ax2.grid(True); ax2.legend()
        fig.tight_layout()
        self.canvas_widget = FigureCanvasTkAgg(fig, master=self.chart_frame)
        self.canvas_widget.draw()
        self.canvas_widget.get_tk_widget().pack(fill="both", expand=True)

    def export_csv(self):
        if not self.last_result:
            messagebox.showwarning("Нет данных", "Сначала выполните расчёт или оптимизацию.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="results_synthetic_oil.csv")
        if not path: return
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["Показатель", "Значение"])
            for key, value in self.last_result.items():
                if key == "balances":
                    for k, v in value.items(): writer.writerow([k, v])
                elif isinstance(value, (int, float)):
                    writer.writerow([key, value])
            if self.optimization_rows:
                writer.writerow([])
                writer.writerow(["r", "b", "m_liquid_kg_h", "q_external_MJ_kg"])
                for row in self.optimization_rows:
                    writer.writerow([row["r"], row["b"], row["m_liquid"], row["q_external"]])
        messagebox.showinfo("Экспорт", f"Результаты сохранены:\n{path}")

def main():
    App().mainloop()
