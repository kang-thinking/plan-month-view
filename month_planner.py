import calendar
import json
import sys
import tkinter as tk
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import messagebox, ttk


APP_TITLE = "计划月视图"
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
DATA_FILE = APP_DIR / "plans.json"
DATE_FORMAT = "%Y-%m-%d"
COLORS = {
    "app_bg": "#f5f7fb",
    "panel_bg": "#ffffff",
    "primary": "#1677ff",
    "primary_dark": "#0958d9",
    "primary_soft": "#e6f4ff",
    "primary_border": "#91caff",
    "text": "#1f2937",
    "muted": "#8b95a1",
    "border": "#dbe2ea",
    "soft_border": "#eef2f7",
    "today_bg": "#f0f7ff",
    "selected_bg": "#e6f4ff",
    "other_month_bg": "#f7f9fc",
    "done": "#1677ff",
    "todo": "#d46b08",
    "done_bg": "#d6e8ff",
    "todo_bg": "#ffe1c2",
    "done_bar": "#0958d9",
    "todo_bar": "#ad4e00",
}


def parse_date(value: str) -> date:
    return datetime.strptime(value.strip(), DATE_FORMAT).date()


def format_date(value: date) -> str:
    return value.strftime(DATE_FORMAT)


@dataclass
class PlannerData:
    long_term: list[dict] = field(default_factory=list)
    short_term: list[dict] = field(default_factory=list)
    completed: dict[str, list[str]] = field(default_factory=dict)

    @classmethod
    def load(cls) -> "PlannerData":
        if not DATA_FILE.exists():
            return cls()
        if DATA_FILE.stat().st_size == 0:
            return cls()
        try:
            raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            messagebox.showwarning("数据读取失败", "plans.json 无法读取，将先使用空计划。")
            return cls()
        return cls(
            long_term=cls._normalize_long_term(list(raw.get("long_term", []))),
            short_term=cls._normalize_short_term(list(raw.get("short_term", []))),
            completed=dict(raw.get("completed", {})),
        )

    @staticmethod
    def _new_id(prefix: str) -> str:
        return f"{prefix}-{uuid.uuid4().hex}"

    @classmethod
    def _normalize_long_term(cls, items: list) -> list[dict]:
        normalized = []
        for item in items:
            if isinstance(item, str):
                normalized.append({"id": cls._new_id("long"), "text": item})
            elif isinstance(item, dict) and item.get("text"):
                normalized.append({"id": item.get("id") or cls._new_id("long"), "text": item["text"]})
        return normalized

    @classmethod
    def _normalize_short_term(cls, items: list) -> list[dict]:
        normalized = []
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("start") and item.get("end") and item.get("text"):
                normalized.append(
                    {
                        "id": item.get("id") or cls._new_id("short"),
                        "start": item["start"],
                        "end": item["end"],
                        "text": item["text"],
                    }
                )
        return normalized

    def save(self) -> None:
        raw = {
            "long_term": self.long_term,
            "short_term": self.short_term,
            "completed": self.completed,
        }
        DATA_FILE.write_text(
            json.dumps(raw, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def plans_for_day(self, day: date) -> list[dict]:
        day_key = format_date(day)
        completed_ids = set(self.completed.get(day_key, []))
        items = [
            {
                "id": plan["id"],
                "tag": "长期",
                "text": plan["text"],
                "completed": plan["id"] in completed_ids,
            }
            for plan in self.long_term
        ]
        for plan in self.short_term:
            try:
                start = parse_date(plan["start"])
                end = parse_date(plan["end"])
            except (KeyError, ValueError):
                continue
            if start <= day <= end:
                items.append(
                    {
                        "id": plan["id"],
                        "tag": "短期",
                        "text": plan.get("text", ""),
                        "completed": plan["id"] in completed_ids,
                    }
                )
        return items

    def set_completed(self, day: date, plan_id: str, completed: bool) -> None:
        day_key = format_date(day)
        ids = set(self.completed.get(day_key, []))
        if completed:
            ids.add(plan_id)
        else:
            ids.discard(plan_id)
        if ids:
            self.completed[day_key] = sorted(ids)
        else:
            self.completed.pop(day_key, None)


class MonthPlannerApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1120x760")
        self.minsize(980, 680)
        self.configure(bg=COLORS["app_bg"])

        today = date.today()
        self.current_year = today.year
        self.current_month = today.month
        self.selected_day = today
        self.data = PlannerData.load()

        self.day_buttons: dict[date, tk.Frame] = {}
        self._configure_styles()
        self._build_ui()
        self.refresh_all()

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", font=("Microsoft YaHei UI", 9), background=COLORS["app_bg"], foreground=COLORS["text"])
        style.configure("App.TFrame", background=COLORS["app_bg"])
        style.configure("Panel.TFrame", background=COLORS["panel_bg"])
        style.configure("Title.TLabel", background=COLORS["app_bg"], foreground=COLORS["text"])
        style.configure("Panel.TLabel", background=COLORS["panel_bg"], foreground=COLORS["text"])
        style.configure("SectionTitle.TLabel", background=COLORS["panel_bg"], foreground=COLORS["text"], font=("Microsoft YaHei UI", 10, "bold"))
        style.configure("Subtle.TLabel", background=COLORS["panel_bg"], foreground=COLORS["muted"])
        style.configure("Week.TLabel", background=COLORS["app_bg"], foreground=COLORS["muted"], font=("Microsoft YaHei UI", 10, "bold"))
        style.configure(
            "TButton",
            background="#ffffff",
            foreground=COLORS["primary"],
            bordercolor=COLORS["primary_border"],
            focusthickness=1,
            focuscolor=COLORS["primary_soft"],
            padding=(10, 5),
        )
        style.map("TButton", background=[("active", COLORS["primary_soft"])], foreground=[("active", COLORS["primary"])])
        style.configure("TEntry", fieldbackground="#ffffff", bordercolor=COLORS["border"], lightcolor=COLORS["primary_border"])

    def _make_section(self, parent: ttk.Frame, title: str, row: int, pady: tuple[int, int] = (0, 12)) -> tk.Frame:
        shell = tk.Frame(
            parent,
            bg=COLORS["panel_bg"],
            bd=0,
            highlightthickness=1,
            highlightbackground=COLORS["soft_border"],
            highlightcolor=COLORS["primary_border"],
        )
        shell.grid(row=row, column=0, sticky="ew", pady=pady)
        shell.columnconfigure(0, weight=1)
        ttk.Label(shell, text=title, style="SectionTitle.TLabel").grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 6))
        body = tk.Frame(shell, bg=COLORS["panel_bg"])
        body.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))
        body.columnconfigure(0, weight=1)
        return body

    def _make_listbox(self, parent: tk.Frame, height: int, selectmode: str = "browse") -> tk.Listbox:
        return tk.Listbox(
            parent,
            height=height,
            activestyle="none",
            selectmode=selectmode,
            borderwidth=0,
            relief="flat",
            highlightthickness=1,
            highlightbackground=COLORS["soft_border"],
            highlightcolor=COLORS["primary_border"],
            bg="#ffffff",
            fg=COLORS["text"],
            selectbackground="#dcecff",
            selectforeground=COLORS["text"],
            font=("Microsoft YaHei UI", 10),
        )

    def _make_plan_row(self, parent: tk.Frame, text: str, completed: bool, row: int) -> tk.Frame:
        bg = COLORS["done_bg"] if completed else COLORS["todo_bg"]
        bar = COLORS["done_bar"] if completed else COLORS["todo_bar"]
        item = tk.Frame(parent, bg=bg, bd=0)
        item.grid(row=row, column=0, sticky="ew", pady=(0, 4))
        item.columnconfigure(1, weight=1)
        tk.Frame(item, bg=bar, width=4).grid(row=0, column=0, sticky="ns")
        label = tk.Label(
            item,
            text=text,
            anchor="w",
            bg=bg,
            fg=COLORS["text"],
            padx=8,
            pady=5,
            font=("Microsoft YaHei UI", 10),
        )
        label.grid(row=0, column=1, sticky="ew")
        return item

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=0)
        self.rowconfigure(1, weight=1)

        top_bar = ttk.Frame(self, padding=(16, 14, 16, 8), style="App.TFrame")
        top_bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        top_bar.columnconfigure(2, weight=1)

        ttk.Button(top_bar, text="上个月", command=self.previous_month).grid(row=0, column=0)
        ttk.Button(top_bar, text="下个月", command=self.next_month).grid(row=0, column=1, padx=(8, 18))

        self.month_label = ttk.Label(top_bar, font=("Microsoft YaHei UI", 18, "bold"), style="Title.TLabel")
        self.month_label.grid(row=0, column=2, sticky="w")

        ttk.Button(top_bar, text="回到今天", command=self.go_today).grid(row=0, column=3)

        calendar_wrap = ttk.Frame(self, padding=(16, 8, 10, 16), style="App.TFrame")
        calendar_wrap.grid(row=1, column=0, sticky="nsew")
        calendar_wrap.columnconfigure(tuple(range(7)), weight=1, uniform="days")
        calendar_wrap.rowconfigure(tuple(range(1, 7)), weight=1, uniform="weeks")

        week_names = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        for index, name in enumerate(week_names):
            ttk.Label(calendar_wrap, text=name, anchor="center", style="Week.TLabel").grid(
                row=0,
                column=index,
                sticky="ew",
                padx=0,
                pady=(0, 6),
            )

        self.calendar_wrap = calendar_wrap

        side_shell = ttk.Frame(self, padding=(10, 8, 16, 16), width=360, style="App.TFrame")
        side_shell.grid(row=1, column=1, sticky="nsew")
        side_shell.grid_propagate(False)
        side_shell.columnconfigure(0, weight=1)
        side_shell.rowconfigure(0, weight=1)

        side_canvas = tk.Canvas(side_shell, highlightthickness=0, borderwidth=0, bg=COLORS["panel_bg"])
        side_scrollbar = ttk.Scrollbar(side_shell, orient="vertical", command=side_canvas.yview)
        side_canvas.configure(yscrollcommand=side_scrollbar.set)
        side_canvas.grid(row=0, column=0, sticky="nsew")
        side_scrollbar.grid(row=0, column=1, sticky="ns")

        side = ttk.Frame(side_canvas, style="Panel.TFrame")
        side_window = side_canvas.create_window((0, 0), window=side, anchor="nw")

        def update_scroll_region(_event: tk.Event) -> None:
            side_canvas.configure(scrollregion=side_canvas.bbox("all"))

        def update_inner_width(event: tk.Event) -> None:
            side_canvas.itemconfigure(side_window, width=event.width)

        def scroll_side_panel(event: tk.Event) -> None:
            side_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        side.bind("<Configure>", update_scroll_region)
        side_canvas.bind("<Configure>", update_inner_width)
        side_canvas.bind_all("<MouseWheel>", scroll_side_panel)
        side.columnconfigure(0, weight=1)

        self.selected_label = ttk.Label(side, font=("Microsoft YaHei UI", 14, "bold"), style="Panel.TLabel")
        self.selected_label.grid(row=0, column=0, sticky="ew", padx=2, pady=(2, 10))

        day_section = self._make_section(side, "当天计划", 1)
        self.day_plan_frame = tk.Frame(day_section, bg="#ffffff", highlightthickness=1, highlightbackground=COLORS["soft_border"])
        self.day_plan_frame.grid(row=0, column=0, sticky="ew")
        self.day_plan_frame.columnconfigure(0, weight=1)

        long_section = self._make_section(side, "长期计划", 2)
        self.long_entry = ttk.Entry(long_section)
        self.long_entry.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ttk.Button(long_section, text="添加到每天", command=self.add_long_plan).grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.long_list = self._make_listbox(long_section, height=6, selectmode="extended")
        self.long_list.grid(row=2, column=0, sticky="ew", pady=(0, 6))
        ttk.Button(long_section, text="删除选中的长期计划", command=self.delete_long_plan).grid(row=3, column=0, sticky="ew")

        short_section = self._make_section(side, "短期计划", 3, pady=(0, 0))
        short_form = tk.Frame(short_section, bg=COLORS["panel_bg"])
        short_form.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        short_form.columnconfigure(1, weight=1)

        ttk.Label(short_form, text="开始", style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        self.short_start = ttk.Entry(short_form)
        self.short_start.grid(row=0, column=1, sticky="ew", padx=(8, 0), pady=2)

        ttk.Label(short_form, text="结束", style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        self.short_end = ttk.Entry(short_form)
        self.short_end.grid(row=1, column=1, sticky="ew", padx=(8, 0), pady=2)

        ttk.Label(short_form, text="内容", style="Panel.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        self.short_text = ttk.Entry(short_form)
        self.short_text.grid(row=2, column=1, sticky="ew", padx=(8, 0), pady=2)

        ttk.Button(short_section, text="添加到时间段", command=self.add_short_plan).grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.short_list = self._make_listbox(short_section, height=7, selectmode="extended")
        self.short_list.grid(row=2, column=0, sticky="ew", pady=(0, 6))
        ttk.Button(short_section, text="删除选中的短期计划", command=self.delete_short_plan).grid(row=3, column=0, sticky="ew")

        today_text = format_date(date.today())
        self.short_start.insert(0, today_text)
        self.short_end.insert(0, today_text)

    def refresh_all(self) -> None:
        self.refresh_calendar()
        self.refresh_lists()
        self.refresh_selected_day()

    def refresh_calendar(self) -> None:
        for widget in self.calendar_wrap.grid_slaves():
            info = widget.grid_info()
            if int(info["row"]) > 0:
                widget.destroy()

        self.day_buttons.clear()
        self.month_label.config(text=f"{self.current_year} 年 {self.current_month} 月")

        month_rows = calendar.Calendar(firstweekday=0).monthdatescalendar(self.current_year, self.current_month)
        today = date.today()
        while len(month_rows) < 6:
            month_rows.append([month_rows[-1][-1] + timedelta(days=offset) for offset in range(1, 8)])

        for row_index, week in enumerate(month_rows, start=1):
            for column_index, day in enumerate(week):
                in_current_month = day.month == self.current_month
                is_today = day == today
                is_selected = day == self.selected_day

                frame = tk.Frame(
                    self.calendar_wrap,
                    bd=0,
                    relief="flat",
                    background=self._day_background(in_current_month, is_today, is_selected),
                    highlightthickness=2 if is_selected else 1,
                    highlightbackground=COLORS["primary"] if is_selected else COLORS["soft_border"],
                    highlightcolor=COLORS["primary"],
                )
                frame.grid(row=row_index, column=column_index, sticky="nsew", padx=0, pady=0)
                frame.columnconfigure(0, weight=1)
                frame.rowconfigure(1, weight=1)
                self.day_buttons[day] = frame

                if not in_current_month:
                    continue

                day_label = tk.Label(
                    frame,
                    text=str(day.day),
                    anchor="w",
                    padx=9,
                    pady=6,
                    bg=frame["background"],
                    fg=COLORS["primary_dark"] if is_today else COLORS["text"],
                    font=("Microsoft YaHei UI", 11, "bold" if is_today else "normal"),
                )
                day_label.grid(row=0, column=0, sticky="ew")

                preview = tk.Frame(
                    frame,
                    bg=frame["background"],
                    cursor="hand2",
                )
                preview.grid(row=1, column=0, sticky="nsew", padx=7, pady=(0, 7))
                preview.columnconfigure(0, weight=1)
                self._insert_preview_blocks(preview, day)

                for target in (frame, day_label, preview):
                    target.bind("<Button-1>", lambda _event, selected=day: self.select_day(selected))

    def _day_background(self, in_current_month: bool, is_today: bool, is_selected: bool) -> str:
        if is_selected:
            return COLORS["selected_bg"]
        if is_today:
            return COLORS["today_bg"]
        if in_current_month:
            return COLORS["panel_bg"]
        return COLORS["other_month_bg"]

    def _insert_preview_blocks(self, preview: tk.Frame, day: date) -> None:
        items = self.data.plans_for_day(day)
        if not items:
            return
        for index, item in enumerate(items[:3]):
            bg = COLORS["done_bg"] if item["completed"] else COLORS["todo_bg"]
            bar = COLORS["done_bar"] if item["completed"] else COLORS["todo_bar"]
            block = tk.Frame(preview, bg=bg, bd=0)
            block.grid(row=index, column=0, sticky="ew", pady=(0, 2))
            block.columnconfigure(1, weight=1)
            tk.Frame(block, bg=bar, width=3).grid(row=0, column=0, sticky="ns")
            tk.Label(
                block,
                text=item["text"],
                anchor="w",
                bg=bg,
                fg=COLORS["text"],
                padx=5,
                pady=1,
                font=("Microsoft YaHei UI", 8, "bold"),
            ).grid(row=0, column=1, sticky="ew")
            for child in block.winfo_children():
                child.bind("<Button-1>", lambda _event, selected=day: self.select_day(selected))
            block.bind("<Button-1>", lambda _event, selected=day: self.select_day(selected))
        if len(items) > 3:
            tk.Label(
                preview,
                text=f"还有 {len(items) - 3} 项...",
                anchor="w",
                bg=preview["bg"],
                fg=COLORS["muted"],
                padx=5,
                font=("Microsoft YaHei UI", 8),
            ).grid(row=3, column=0, sticky="ew")

    def refresh_lists(self) -> None:
        self.long_list.delete(0, "end")
        for item in self.data.long_term:
            self.long_list.insert("end", item["text"])

        self.short_list.delete(0, "end")
        for plan in self.data.short_term:
            self.short_list.insert("end", f"{plan['start']} 至 {plan['end']}  |  {plan['text']}")

    def refresh_selected_day(self) -> None:
        self.selected_label.config(text=f"{format_date(self.selected_day)} 的计划")
        for widget in self.day_plan_frame.winfo_children():
            widget.destroy()
        plans = self.data.plans_for_day(self.selected_day)
        if not plans:
            tk.Label(
                self.day_plan_frame,
                text="这一天还没有计划",
                anchor="w",
                bg="#ffffff",
                fg=COLORS["muted"],
                padx=8,
                pady=8,
                font=("Microsoft YaHei UI", 10),
            ).grid(row=0, column=0, sticky="ew")
            return
        for index, item in enumerate(plans):
            row = self._make_plan_row(self.day_plan_frame, item["text"], item["completed"], index)
            for target in (row, *row.winfo_children()):
                target.bind("<Double-Button-1>", lambda _event, selected=index: self.toggle_day_plan_by_index(selected))

    def select_day(self, selected: date) -> None:
        self.selected_day = selected
        if selected.year != self.current_year or selected.month != self.current_month:
            self.current_year = selected.year
            self.current_month = selected.month
        self.refresh_all()

    def previous_month(self) -> None:
        if self.current_month == 1:
            self.current_year -= 1
            self.current_month = 12
        else:
            self.current_month -= 1
        self.selected_day = date(self.current_year, self.current_month, 1)
        self.refresh_all()

    def next_month(self) -> None:
        if self.current_month == 12:
            self.current_year += 1
            self.current_month = 1
        else:
            self.current_month += 1
        self.selected_day = date(self.current_year, self.current_month, 1)
        self.refresh_all()

    def go_today(self) -> None:
        today = date.today()
        self.current_year = today.year
        self.current_month = today.month
        self.selected_day = today
        self.refresh_all()

    def add_long_plan(self) -> None:
        text = self.long_entry.get().strip()
        if not text:
            messagebox.showinfo("需要内容", "请输入长期计划内容。")
            return
        self.data.long_term.append({"id": self.data._new_id("long"), "text": text})
        self.long_entry.delete(0, "end")
        self.persist_and_refresh()

    def delete_long_plan(self) -> None:
        selection = list(self.long_list.curselection())
        if not selection:
            messagebox.showinfo("请选择计划", "请先选中一个或多个长期计划。")
            return
        for index in sorted(selection, reverse=True):
            plan = self.data.long_term[index]
            self.remove_plan_completion_records(plan["id"])
            del self.data.long_term[index]
        self.persist_and_refresh()

    def add_short_plan(self) -> None:
        text = self.short_text.get().strip()
        if not text:
            messagebox.showinfo("需要内容", "请输入短期计划内容。")
            return
        try:
            start = parse_date(self.short_start.get())
            end = parse_date(self.short_end.get())
        except ValueError:
            messagebox.showerror("日期格式错误", "日期请使用 YYYY-MM-DD 格式，例如 2026-06-28。")
            return
        if start > end:
            messagebox.showerror("日期范围错误", "开始日期不能晚于结束日期。")
            return
        self.data.short_term.append(
            {
                "id": self.data._new_id("short"),
                "start": format_date(start),
                "end": format_date(end),
                "text": text,
            }
        )
        self.short_text.delete(0, "end")
        self.persist_and_refresh()

    def delete_short_plan(self) -> None:
        selection = list(self.short_list.curselection())
        if not selection:
            messagebox.showinfo("请选择计划", "请先选中一个或多个短期计划。")
            return
        for index in sorted(selection, reverse=True):
            plan = self.data.short_term[index]
            self.remove_plan_completion_records(plan["id"])
            del self.data.short_term[index]
        self.persist_and_refresh()

    def toggle_double_clicked_day_plan(self, event: tk.Event) -> None:
        self.toggle_day_plan_by_index(0)

    def toggle_day_plan_by_index(self, index: int) -> None:
        plans = self.data.plans_for_day(self.selected_day)
        if not plans:
            messagebox.showinfo("请选择任务", "这一天还没有可标记的任务。")
            return
        if index >= len(plans):
            messagebox.showinfo("请选择任务", "请先选中一个有效任务。")
            return
        plan = plans[index]
        self.data.set_completed(self.selected_day, plan["id"], not plan["completed"])
        self.persist_and_refresh()

    def remove_plan_completion_records(self, plan_id: str) -> None:
        empty_days = []
        for day_key, ids in self.data.completed.items():
            filtered = [item_id for item_id in ids if item_id != plan_id]
            if filtered:
                self.data.completed[day_key] = filtered
            else:
                empty_days.append(day_key)
        for day_key in empty_days:
            self.data.completed.pop(day_key, None)

    def persist_and_refresh(self) -> None:
        self.data.save()
        self.refresh_all()


if __name__ == "__main__":
    app = MonthPlannerApp()
    app.mainloop()
