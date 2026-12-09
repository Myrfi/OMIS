"""Графический интерфейс (<<UI>> ИнтерфейсПриложения) на tkinter,
стилизованный по макетам Рис. 7.1–7.6 с полной реализацией всех прецедентов Рис. 3,
базовой диаграммы классов Рис. 5, трёх направлений развития (Рис. 6.1–6.3)
и точностью ввода/отображения до 1 копейки (0.01 BYN)."""

from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ImportError:
    tk = None  # type: ignore
    filedialog = None  # type: ignore
    messagebox = None  # type: ignore
    ttk = None  # type: ignore
from typing import Callable, Dict, List, Optional, Tuple

from controllers.controllers import (
    КонтроллерАналитики,
    КонтроллерБюджета,
    КонтроллерПользователей,
    КонтроллерТранзакций,
)
from extensions.ai_advisor import АнализаторПаттернов, ПрогнозаторРасходов
from extensions.banking import АдаптерСбербанка, АдаптерТинькофф, ИмпортерТранзакций
from extensions.family import ГлаваСемьи, ОбщаяЦель, СемейныйБюджет, ЧленСемьиРоль
from ui.ui_state import КонечныйАвтоматUI, СостояниеUI


# ---------------------------------------------------------------------------
# Цветовая палитра и иконки по макетам Рис. 7.1–7.6
# ---------------------------------------------------------------------------
BG_WHITE = "#FFFFFF"
BG_SOFT = "#F3F5F9"
BORDER_LIGHT = "#E6EAF2"
BLUE_PRIMARY = "#1055CC"
BLUE_HOVER = "#0C44A6"
TEXT_DARK = "#111827"
TEXT_MUTED = "#6B7280"
GREEN_INCOME = "#159957"
RED_ALERT = "#DC2626"

CHART_COLORS = ["#1565D8", "#2BB5A8", "#F59E0B", "#8B5CF6", "#F87171", "#10B981"]

CATEGORY_STYLE: Dict[str, Tuple[str, str, str]] = {
    "Продукты": ("🛒", "#EBF2FF", "#1055CC"),
    "Транспорт": ("🚗", "#E8F7EE", "#15803D"),
    "Такси": ("🚗", "#EBF2FF", "#1055CC"),
    "Жильё": ("🏠", "#FFF1E6", "#D97706"),
    "Развлечения": ("🎬", "#F3E8FF", "#7C3AED"),
    "Аптека": ("✚", "#E6F7F7", "#0F766E"),
    "Кафе": ("☕", "#FEF3C7", "#B45309"),
    "Зарплата": ("💼", "#E8F7EE", "#15803D"),
    "Подработка": ("💰", "#E8F7EE", "#15803D"),
    "Подписка": ("▶", "#F3E8FF", "#7C3AED"),
    "Общий": ("◎", "#EBF2FF", "#1055CC"),
}


def _fmt_byn(amount: Decimal) -> str:
    return f"{Decimal(str(amount)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f} BYN"


def _parse_money(raw: str) -> Decimal:
    cleaned = raw.strip().replace(" ", "").replace(",", ".")
    if not cleaned:
        raise InvalidOperation("empty")
    if cleaned.startswith("."):
        cleaned = "0" + cleaned
    val = Decimal(cleaned)
    if val < Decimal("0.01"):
        raise InvalidOperation("too_small")
    exp = val.as_tuple().exponent
    if isinstance(exp, int) and exp < -2:
        raise InvalidOperation("too_many_decimals")
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _draw_round_rect(
    canvas: "tk.Canvas",
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    r: float = 16,
    **kwargs,
) -> int:
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


def _pill_button(
    parent: "tk.Widget",
    text: str,
    command: Callable[[], None],
    bg: str = BLUE_PRIMARY,
    fg: str = "#FFFFFF",
    outline: str = "",
    width: int = 340,
    height: int = 44,
    radius: int = 22,
    font: Tuple = ("Helvetica", 11, "bold"),
    parent_bg: str = BG_WHITE,
) -> "tk.Canvas":
    c = tk.Canvas(
        parent,
        width=width,
        height=height,
        bg=parent_bg,
        highlightthickness=0,
        cursor="hand2",
    )
    rect = _draw_round_rect(
        c, 2, 2, width - 2, height - 2, r=radius, fill=bg, outline=outline or bg, width=1
    )
    c.create_text(width / 2, height / 2, text=text, fill=fg, font=font)
    c.bind("<Button-1>", lambda _e: command())
    c.bind("<Enter>", lambda _e: c.itemconfig(rect, fill=BLUE_HOVER, outline=BLUE_HOVER) if bg == BLUE_PRIMARY else None)
    c.bind("<Leave>", lambda _e: c.itemconfig(rect, fill=bg, outline=outline or bg))
    return c


def _segmented_control(
    parent: "tk.Widget",
    options: List[Tuple[str, str]],
    active_value: str,
    on_select: Callable[[str], None],
    width: int = 360,
    height: int = 38,
    parent_bg: str = BG_WHITE,
) -> "tk.Canvas":
    c = tk.Canvas(
        parent,
        width=width,
        height=height,
        bg=parent_bg,
        highlightthickness=0,
        cursor="hand2",
    )
    _draw_round_rect(c, 1, 1, width - 1, height - 1, r=height / 2, fill=BG_SOFT, outline=BG_SOFT)
    seg_w = (width - 4) / len(options)
    for idx, (label, val) in enumerate(options):
        x1 = 2 + idx * seg_w
        x2 = x1 + seg_w
        is_active = val == active_value
        if is_active:
            _draw_round_rect(
                c, x1, 2, x2, height - 2, r=(height - 4) / 2, fill=BLUE_PRIMARY, outline=BLUE_PRIMARY
            )
        c.create_text(
            (x1 + x2) / 2,
            height / 2,
            text=label,
            fill="#FFFFFF" if is_active else TEXT_DARK,
            font=("Helvetica", 10, "bold" if is_active else "normal"),
        )

    def _click(event):
        idx = int((event.x - 2) // seg_w)
        if 0 <= idx < len(options):
            on_select(options[idx][1])

    c.bind("<Button-1>", _click)
    return c


def _pill_progress(
    parent: "tk.Widget",
    pct: int,
    width: int = 180,
    height: int = 10,
    color: str = BLUE_PRIMARY,
    bg: str = BG_WHITE,
) -> "tk.Canvas":
    c = tk.Canvas(parent, width=width, height=height, bg=bg, highlightthickness=0)
    _draw_round_rect(c, 0, 1, width, height - 1, r=height / 2, fill="#E5EAF2", outline="")
    fill_w = max(height, int(width * min(max(pct, 0), 100) / 100)) if pct > 0 else 0
    if fill_w > 0:
        _draw_round_rect(c, 0, 1, fill_w, height - 1, r=height / 2, fill=color, outline="")
    return c


def _circle_badge(
    parent: "tk.Widget",
    category: str,
    size: int = 40,
    parent_bg: str = BG_WHITE,
) -> "tk.Canvas":
    icon, circle_bg, icon_fg = CATEGORY_STYLE.get(category, ("•", "#EBF2FF", BLUE_PRIMARY))
    c = tk.Canvas(parent, width=size, height=size, bg=parent_bg, highlightthickness=0)
    c.create_oval(2, 2, size - 2, size - 2, fill=circle_bg, outline="")
    c.create_text(size / 2, size / 2, text=icon, fill=icon_fg, font=("Helvetica", int(size * 0.42)))
    return c


def _scrollable_frame(parent: "tk.Widget", bg: str = BG_WHITE) -> Tuple["tk.Frame", "tk.Frame"]:
    outer = tk.Frame(parent, bg=bg)
    canvas = tk.Canvas(outer, bg=bg, highlightthickness=0)
    scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
    inner = tk.Frame(canvas, bg=bg)

    inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
    win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
    canvas.bind("<Configure>", lambda e: canvas.itemconfig(win_id, width=e.width))
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    def _on_wheel(event):
        delta = -1 * (event.delta // 120) if abs(event.delta) >= 120 else -event.delta
        canvas.yview_scroll(int(delta), "units")

    canvas.bind_all("<MouseWheel>", _on_wheel)
    return outer, inner


def _format_ru_date(d: date) -> str:
    months = [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря",
    ]
    today = date.today()
    base = f"{d.day} {months[d.month - 1]}"
    if d == today:
        return f"Сегодня, {base}"
    if (today - d).days == 1:
        return f"Вчера, {base}"
    return base


class ИнтерфейсПриложения:
    """Класс <<UI>> ИнтерфейсПриложения из базовой диаграммы классов (Рис. 5)."""

    def __init__(
        self,
        контроллер_пользователей: КонтроллерПользователей,
        контроллер_транзакций: КонтроллерТранзакций,
        контроллер_бюджета: КонтроллерБюджета,
        контроллер_аналитики: КонтроллерАналитики,
        импортер: Optional[ИмпортерТранзакций] = None,
        прогнозатор: Optional[ПрогнозаторРасходов] = None,
        анализатор: Optional[АнализаторПаттернов] = None,
        семейный_бюджет: Optional[СемейныйБюджет] = None,
    ) -> None:
        self.контроллер_пользователей = контроллер_пользователей
        self.контроллер_транзакций = контроллер_транзакций
        self.контроллер_бюджета = контроллер_бюджета
        self.контроллер_аналитики = контроллер_аналитики
        self.импортер = импортер
        self.прогнозатор = прогнозатор
        self.анализатор = анализатор
        self.семейный_бюджет = семейный_бюджет
        self.автомат = КонечныйАвтоматUI()

        self.root = None
        self.container = None
        self._selected_period = "месяц"
        self._report_type = "расход"
        self._history_filter = "все"
        self._history_period = "все"
        self._history_search = ""
        self._show_search = False

    def запустить_ui(self) -> None:
        if tk is None:
            raise RuntimeError("Модуль tkinter не установлен в вашей среде Python.")
        self.root = tk.Tk()
        self.root.title("Личный Бюджет — Учёт финансов (BYN)")
        self.root.geometry("420x800")
        self.root.minsize(395, 720)
        self.root.configure(bg=BG_WHITE)

        self.container = tk.Frame(self.root, bg=BG_WHITE)
        self.container.pack(fill="both", expand=True)

        self.отобразитьЭкранАвторизации()
        self.root.mainloop()

    def _clear(self) -> None:
        if not self.container:
            return
        for widget in self.container.winfo_children():
            widget.destroy()

    def _user_id(self) -> Optional[int]:
        u = self.контроллер_пользователей.текущий_пользователь
        return u.id if u else None

    def показатьУведомление(self, текст: str, заголовок: str = "Уведомление") -> None:
        if self.root:
            messagebox.showwarning(заголовок, текст, parent=self.root)
        else:
            print(f"[{заголовок}] {текст}")

    # ------------------------------------------------------------------
    # Рис. 7.1 — Экран авторизации / выбора предустановленных пользователей
    # ------------------------------------------------------------------
    def отобразитьЭкранАвторизации(self) -> None:
        self.автомат.перейти(СостояниеUI.ЭКРАН_АВТОРИЗАЦИИ)
        self._clear()

        page = tk.Frame(self.container, bg=BG_WHITE, padx=26, pady=16)
        page.pack(fill="both", expand=True)

        logo = tk.Canvas(page, width=58, height=58, bg=BG_WHITE, highlightthickness=0)
        logo.pack(pady=(12, 8))
        logo.create_arc(5, 5, 53, 53, start=90, extent=270, fill="#0D2B6B", outline=BG_WHITE, width=2)
        logo.create_arc(11, 2, 56, 47, start=0, extent=90, fill="#1055CC", outline=BG_WHITE, width=2)

        tk.Label(
            page, text="Личный Бюджет", font=("Helvetica", 21, "bold"), bg=BG_WHITE, fg=TEXT_DARK
        ).pack()
        tk.Label(
            page, text="Войдите в свой аккаунт", font=("Helvetica", 10), bg=BG_WHITE, fg=TEXT_MUTED
        ).pack(pady=(2, 16))

        # Блок быстрого выбора пользователей, созданных при запуске программы
        users = self.контроллер_пользователей.получитьВсехПользователей()
        email_var = tk.StringVar(value="example@mail.ru")
        pass_var = tk.StringVar(value="123456")

        if users:
            demo_box = tk.Frame(page, bg=BG_SOFT, padx=10, pady=8)
            demo_box.pack(fill="x", pady=(0, 14))
            tk.Label(
                demo_box,
                text="Пользователи системы (пароль: 123456):",
                font=("Helvetica", 9, "bold"),
                bg=BG_SOFT,
                fg=TEXT_MUTED,
                anchor="w",
            ).pack(fill="x", pady=(0, 4))
            chips = tk.Frame(demo_box, bg=BG_SOFT)
            chips.pack(fill="x")
            for u in users[:3]:
                short_name = u.имя.split(" ")[0]
                role_hint = ""
                if self.семейный_бюджет:
                    r = self.семейный_бюджет.получить_роль(u.id)
                    if r:
                        role_hint = f"\n({r.название_роли})"
                btn = tk.Button(
                    chips,
                    text=f"{short_name}{role_hint}",
                    command=lambda em=u.email: (email_var.set(em), pass_var.set("123456")),
                    bg=BG_WHITE,
                    fg=BLUE_PRIMARY,
                    font=("Helvetica", 8, "bold"),
                    relief="flat",
                    cursor="hand2",
                    pady=4,
                )
                btn.pack(side="left", expand=True, fill="x", padx=2)

        email_box = tk.Frame(page, bg=BG_WHITE, highlightbackground=BORDER_LIGHT, highlightthickness=1, padx=12, pady=8)
        email_box.pack(fill="x", pady=(0, 10))
        tk.Label(email_box, text="✉", font=("Helvetica", 15), bg=BG_WHITE, fg="#9CA3AF").pack(side="left", padx=(0, 10))
        email_col = tk.Frame(email_box, bg=BG_WHITE)
        email_col.pack(side="left", fill="x", expand=True)
        tk.Label(email_col, text="Email", font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_MUTED, anchor="w").pack(fill="x")
        tk.Entry(email_col, textvariable=email_var, font=("Helvetica", 12), bg=BG_WHITE, fg=TEXT_DARK, bd=0, highlightthickness=0).pack(fill="x")

        pass_box = tk.Frame(page, bg=BG_WHITE, highlightbackground=BORDER_LIGHT, highlightthickness=1, padx=12, pady=8)
        pass_box.pack(fill="x", pady=(0, 6))
        tk.Label(pass_box, text="🔒", font=("Helvetica", 14), bg=BG_WHITE, fg="#9CA3AF").pack(side="left", padx=(0, 10))
        pass_col = tk.Frame(pass_box, bg=BG_WHITE)
        pass_col.pack(side="left", fill="x", expand=True)
        tk.Label(pass_col, text="Пароль", font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_MUTED, anchor="w").pack(fill="x")
        pass_entry = tk.Entry(pass_col, textvariable=pass_var, show="•", font=("Helvetica", 12), bg=BG_WHITE, fg=TEXT_DARK, bd=0, highlightthickness=0)
        pass_entry.pack(fill="x")

        show_pass = {"visible": False}

        def toggle_pass():
            show_pass["visible"] = not show_pass["visible"]
            pass_entry.configure(show="" if show_pass["visible"] else "•")

        tk.Button(
            pass_box, text="👁", command=toggle_pass, bg=BG_WHITE, fg="#9CA3AF", bd=0, relief="flat", cursor="hand2"
        ).pack(side="right")

        forgot = tk.Label(page, text="Забыли пароль?", font=("Helvetica", 10, "bold"), bg=BG_WHITE, fg=BLUE_PRIMARY, cursor="hand2")
        forgot.pack(anchor="e", pady=(2, 14))
        forgot.bind(
            "<Button-1>",
            lambda _e: self.показатьУведомление(
                "Восстановление пароля не предусмотрено объектной моделью.\nДемо-аккаунты: example@mail.ru, family@mail.ru, user@mail.ru (пароль 123456).",
                "Восстановление пароля",
            ),
        )

        def on_login() -> None:
            user = self.контроллер_пользователей.авторизовать(email_var.get(), pass_var.get())
            if user:
                self.отобразитьГлавныйЭкран()
            else:
                self.показатьУведомление("Неверный email или пароль.", "Ошибка авторизации")

        _pill_button(page, "Войти", on_login, width=360, height=46, radius=14).pack(pady=(0, 16))

        div = tk.Frame(page, bg=BG_WHITE)
        div.pack(fill="x", pady=(0, 12))
        tk.Frame(div, bg=BORDER_LIGHT, height=1).pack(side="left", fill="x", expand=True, pady=8)
        tk.Label(div, text="  или  ", bg=BG_SOFT, fg=TEXT_MUTED, font=("Helvetica", 9)).pack(side="left", padx=6)
        tk.Frame(div, bg=BORDER_LIGHT, height=1).pack(side="left", fill="x", expand=True, pady=8)

        social = tk.Frame(page, bg=BG_WHITE)
        social.pack(fill="x", pady=(0, 16))
        _pill_button(
            social,
            "VK",
            lambda: self.показатьУведомление("Вход через VK отсутствует в диаграмме классов (заглушка макета).", "VK"),
            bg=BG_WHITE,
            fg=BLUE_PRIMARY,
            outline=BORDER_LIGHT,
            width=170,
            height=42,
            radius=12,
        ).pack(side="left", expand=True, padx=(0, 6))
        _pill_button(
            social,
            "G  Google",
            lambda: self.показатьУведомление("Вход через Google отсутствует в диаграмме классов (заглушка макета).", "Google"),
            bg=BG_WHITE,
            fg=TEXT_DARK,
            outline=BORDER_LIGHT,
            width=170,
            height=42,
            radius=12,
        ).pack(side="left", expand=True, padx=(6, 0))

        foot = tk.Frame(page, bg=BG_WHITE)
        foot.pack(side="bottom", pady=6)
        tk.Label(foot, text="Нет аккаунта? ", font=("Helvetica", 10), bg=BG_WHITE, fg=TEXT_MUTED).pack(side="left")
        reg_lbl = tk.Label(foot, text="Зарегистрироваться", font=("Helvetica", 10, "bold"), bg=BG_WHITE, fg=BLUE_PRIMARY, cursor="hand2")
        reg_lbl.pack(side="left")
        reg_lbl.bind("<Button-1>", lambda _e: self._open_register_dialog())

    def _open_register_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("Регистрация и настройка профиля")
        dlg.geometry("350x350")
        dlg.configure(bg=BG_WHITE)

        tk.Label(dlg, text="Регистрация и настройка профиля", font=("Helvetica", 13, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(pady=(14, 10))

        tk.Label(dlg, text="Имя", bg=BG_WHITE, fg=TEXT_MUTED).pack(anchor="w", padx=20)
        name_var = tk.StringVar()
        tk.Entry(dlg, textvariable=name_var, bd=1, relief="solid").pack(fill="x", padx=20, ipady=4, pady=(2, 8))

        tk.Label(dlg, text="Email", bg=BG_WHITE, fg=TEXT_MUTED).pack(anchor="w", padx=20)
        email_var = tk.StringVar()
        tk.Entry(dlg, textvariable=email_var, bd=1, relief="solid").pack(fill="x", padx=20, ipady=4, pady=(2, 8))

        tk.Label(dlg, text="Пароль (от 4 символов)", bg=BG_WHITE, fg=TEXT_MUTED).pack(anchor="w", padx=20)
        pass_var = tk.StringVar()
        tk.Entry(dlg, textvariable=pass_var, show="•", bd=1, relief="solid").pack(fill="x", padx=20, ipady=4, pady=(2, 8))

        tk.Label(dlg, text="Общий месячный лимит (BYN)", bg=BG_WHITE, fg=TEXT_MUTED).pack(anchor="w", padx=20)
        lim_var = tk.StringVar(value="2000.00")
        tk.Entry(dlg, textvariable=lim_var, bd=1, relief="solid").pack(fill="x", padx=20, ipady=4, pady=(2, 14))

        def do_reg():
            try:
                lim_val = _parse_money(lim_var.get())
                user = self.контроллер_пользователей.зарегистрировать(
                    email_var.get(), pass_var.get(), имя=name_var.get()
                )
                for c in ("Продукты", "Транспорт", "Жильё", "Развлечения"):
                    self.контроллер_транзакций.добавитьКатегорию(c, "расход", пользователь_id=user.id)
                self.контроллер_транзакций.добавитьКатегорию("Зарплата", "доход", пользователь_id=user.id)
                self.контроллер_бюджета.установитьЛимит(lim_val, "месяц", "Общий", пользователь_id=user.id)
                dlg.destroy()
                messagebox.showinfo("Регистрация", f"Профиль «{user.имя}» создан!", parent=self.root)
                self.отобразитьГлавныйЭкран()
            except (ValueError, InvalidOperation) as exc:
                messagebox.showerror("Ошибка", str(exc), parent=dlg)

        _pill_button(dlg, "Создать аккаунт", do_reg, width=290, height=42, radius=21).pack()

    # ------------------------------------------------------------------
    # Нижняя панель навигации (Рис. 7.2: Главная | Лимиты | Настройки)
    # ------------------------------------------------------------------
    def _build_bottom_nav(self, active: str) -> None:
        tk.Frame(self.container, bg=BORDER_LIGHT, height=1).pack(side="bottom", fill="x")
        nav = tk.Frame(self.container, bg=BG_WHITE, pady=6)
        nav.pack(side="bottom", fill="x")

        items = [
            ("📊", "Главная", self.отобразитьГлавныйЭкран),
            ("⏱", "Лимиты", self.отобразитьЛимиты),
            ("⚙", "Настройки", self._show_settings_dialog),
        ]
        for icon, label, cmd in items:
            is_active = label == active
            col = tk.Frame(nav, bg=BG_WHITE, cursor="hand2")
            col.pack(side="left", expand=True, fill="x")
            fg = BLUE_PRIMARY if is_active else TEXT_MUTED
            l1 = tk.Label(col, text=icon, font=("Helvetica", 15), bg=BG_WHITE, fg=fg, cursor="hand2")
            l1.pack()
            l2 = tk.Label(col, text=label, font=("Helvetica", 9, "bold" if is_active else "normal"), bg=BG_WHITE, fg=fg, cursor="hand2")
            l2.pack()
            for w in (col, l1, l2):
                w.bind("<Button-1>", lambda _e, fn=cmd: fn())

    def _show_settings_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("Профиль, модули и настройки")
        dlg.geometry("360x450")
        dlg.configure(bg=BG_WHITE)

        user = self.контроллер_пользователей.текущий_пользователь
        tk.Label(dlg, text="Профиль и возможности", font=("Helvetica", 14, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(pady=(14, 2))
        if user:
            role_str = ""
            if self.семейный_бюджет:
                r = self.семейный_бюджет.получить_роль(user.id)
                if r:
                    role_str = f" • {r.название_роли}"
            tk.Label(dlg, text=f"{user.имя} ({user.email}){role_str}", font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_MUTED).pack(pady=(0, 12))

        _pill_button(
            dlg,
            "👤 Настроить профиль и категории",
            lambda: (dlg.destroy(), self._open_profile_and_categories_dialog()),
            bg=BG_SOFT,
            fg=TEXT_DARK,
            width=300,
            height=40,
            radius=12,
        ).pack(pady=4)

        _pill_button(
            dlg,
            "🏦 Импорт транзакций из банка (API)",
            lambda: (dlg.destroy(), self._open_bank_import_dialog()),
            bg=BG_SOFT,
            fg=TEXT_DARK,
            width=300,
            height=40,
            radius=12,
        ).pack(pady=4)

        _pill_button(
            dlg,
            "🤖 ИИ-финансовый советник и прогноз",
            lambda: (dlg.destroy(), self._open_ai_advisor_dialog()),
            bg=BG_SOFT,
            fg=TEXT_DARK,
            width=300,
            height=40,
            radius=12,
        ).pack(pady=4)

        _pill_button(
            dlg,
            "👨‍👩‍👧 Семейный бюджет и общие цели",
            lambda: (dlg.destroy(), self._open_family_budget_dialog()),
            bg=BG_SOFT,
            fg=TEXT_DARK,
            width=300,
            height=40,
            radius=12,
        ).pack(pady=4)

        _pill_button(
            dlg,
            "📄 Архив отчётов и экспорт",
            lambda: (dlg.destroy(), self._open_reports_archive_dialog()),
            bg=BG_SOFT,
            fg=TEXT_DARK,
            width=300,
            height=40,
            radius=12,
        ).pack(pady=4)

        _pill_button(
            dlg,
            "🔔 Уведомления о лимитах",
            lambda: (dlg.destroy(), self._open_notifications_dialog()),
            bg=BG_SOFT,
            fg=TEXT_DARK,
            width=300,
            height=40,
            radius=12,
        ).pack(pady=4)

        _pill_button(
            dlg,
            "Сменить пользователя / Выйти",
            lambda: (dlg.destroy(), self._logout()),
            bg="#FEE2E2",
            fg=RED_ALERT,
            width=300,
            height=40,
            radius=12,
        ).pack(pady=(12, 4))

    def _logout(self) -> None:
        self.контроллер_пользователей.текущий_пользователь = None
        self.автомат.перейти(СостояниеUI.ЭКРАН_АВТОРИЗАЦИИ)
        self.отобразитьЭкранАвторизации()

    # ------------------------------------------------------------------
    # Настройка профиля и справочника категорий (Рис. 3)
    # ------------------------------------------------------------------
    def _open_profile_and_categories_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("Профиль и категории")
        dlg.geometry("380x480")
        dlg.configure(bg=BG_WHITE)

        user = self.контроллер_пользователей.текущий_пользователь
        uid = self._user_id()

        tk.Label(dlg, text="Настройка профиля", font=("Helvetica", 13, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(anchor="w", padx=16, pady=(12, 6))
        name_row = tk.Frame(dlg, bg=BG_WHITE)
        name_row.pack(fill="x", padx=16, pady=(0, 12))
        name_var = tk.StringVar(value=user.имя if user else "")
        tk.Entry(name_row, textvariable=name_var, bd=1, relief="solid").pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 8))

        def save_name():
            if not user:
                return
            try:
                self.контроллер_пользователей.обновитьПрофиль(user.id, name_var.get())
                messagebox.showinfo("Профиль", "Имя профиля обновлено.", parent=dlg)
                self.отобразитьГлавныйЭкран()
            except ValueError as exc:
                messagebox.showerror("Ошибка", str(exc), parent=dlg)

        tk.Button(name_row, text="Сохранить", command=save_name, bg=BLUE_PRIMARY, fg="#FFFFFF", relief="flat", padx=10, pady=4, cursor="hand2").pack(side="right")

        tk.Frame(dlg, bg=BORDER_LIGHT, height=1).pack(fill="x", padx=16, pady=6)

        cat_hdr = tk.Frame(dlg, bg=BG_WHITE)
        cat_hdr.pack(fill="x", padx=16, pady=(4, 6))
        tk.Label(cat_hdr, text="Справочник категорий", font=("Helvetica", 12, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left")
        tk.Button(
            cat_hdr,
            text="+ Добавить",
            command=lambda: self._open_add_category_dialog(on_done=lambda: (dlg.destroy(), self._open_profile_and_categories_dialog())),
            bg=BG_SOFT,
            fg=BLUE_PRIMARY,
            font=("Helvetica", 9, "bold"),
            relief="flat",
            cursor="hand2",
        ).pack(side="right")

        outer, inner = _scrollable_frame(dlg, bg=BG_WHITE)
        outer.pack(fill="both", expand=True, padx=16, pady=4)

        for c in self.контроллер_транзакций.получитьКатегории(пользователь_id=uid):
            row = tk.Frame(inner, bg=BG_SOFT, padx=10, pady=6)
            row.pack(fill="x", pady=3)
            tk.Label(row, text=f"{c.название} ({c.тип})", font=("Helvetica", 10), bg=BG_SOFT, fg=TEXT_DARK).pack(side="left")
            tk.Button(
                row,
                text="✕",
                command=lambda cid=c.id: (
                    self.контроллер_транзакций.удалитьКатегорию(cid),
                    dlg.destroy(),
                    self._open_profile_and_categories_dialog(),
                ),
                bg=BG_SOFT,
                fg=RED_ALERT,
                relief="flat",
                cursor="hand2",
            ).pack(side="right")

        _pill_button(dlg, "Готово", dlg.destroy, width=320, height=40, radius=20).pack(pady=10)

    def _open_add_category_dialog(self, default_type: str = "расход", on_done: Optional[Callable[[], None]] = None) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("Новая категория")
        dlg.geometry("320x230")
        dlg.configure(bg=BG_WHITE)

        tk.Label(dlg, text="Название категории", bg=BG_WHITE, fg=TEXT_DARK).pack(anchor="w", padx=16, pady=(14, 2))
        name_var = tk.StringVar()
        tk.Entry(dlg, textvariable=name_var, bd=1, relief="solid").pack(fill="x", padx=16, ipady=4, pady=(0, 10))

        tk.Label(dlg, text="Тип", bg=BG_WHITE, fg=TEXT_DARK).pack(anchor="w", padx=16, pady=(0, 2))
        type_var = tk.StringVar(value=default_type)
        ttk.Combobox(dlg, textvariable=type_var, values=["расход", "доход"], state="readonly").pack(fill="x", padx=16, pady=(0, 16))

        def save_cat():
            try:
                self.контроллер_транзакций.добавитьКатегорию(
                    name_var.get(), type_var.get(), пользователь_id=self._user_id()
                )
                dlg.destroy()
                if on_done:
                    on_done()
                else:
                    messagebox.showinfo("Готово", "Категория добавлена.", parent=self.root)
            except ValueError as exc:
                messagebox.showerror("Ошибка", str(exc), parent=dlg)

        _pill_button(dlg, "Добавить", save_cat, width=280, height=40, radius=20).pack()

    # ------------------------------------------------------------------
    # Направление 1 (Рис. 3, Рис. 6.1): Импорт транзакций из банка (API)
    # ------------------------------------------------------------------
    def _open_bank_import_dialog(self) -> None:
        if not self.импортер:
            self.показатьУведомление("Модуль банковского импорта не инициализирован.")
            return
        dlg = tk.Toplevel(self.root)
        dlg.title("Импорт транзакций из банка (API)")
        dlg.geometry("360x290")
        dlg.configure(bg=BG_WHITE)

        tk.Label(dlg, text="Интеграция с банковскими API", font=("Helvetica", 14, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(pady=(14, 4))
        tk.Label(dlg, text="Выберите банк и период для загрузки выписки", font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_MUTED).pack(pady=(0, 14))

        tk.Label(dlg, text="Банк (БанковскийАдаптер)", bg=BG_WHITE, fg=TEXT_DARK).pack(anchor="w", padx=20)
        bank_var = tk.StringVar(value="Сбербанк")
        ttk.Combobox(dlg, textvariable=bank_var, values=["Сбербанк", "Тинькофф"], state="readonly").pack(fill="x", padx=20, pady=(2, 10))

        tk.Label(dlg, text="Период выписки", bg=BG_WHITE, fg=TEXT_DARK).pack(anchor="w", padx=20)
        period_var = tk.StringVar(value="месяц")
        ttk.Combobox(dlg, textvariable=period_var, values=["неделя", "месяц", "год"], state="readonly").pack(fill="x", padx=20, pady=(2, 18))

        def do_import():
            adapter = АдаптерСбербанка() if bank_var.get() == "Сбербанк" else АдаптерТинькофф()
            imported = self.импортер.импортироватьВыписку(
                adapter, period_var.get(), пользователь_id=self._user_id()
            )
            lines = [f"• {tx.категория}: -{_fmt_byn(tx.сумма)} ({tx.комментарий})" for tx in imported]
            dlg.destroy()
            messagebox.showinfo(
                "Импорт завершён",
                f"Импортировано операций из {bank_var.get()}: {len(imported)}\n\n" + "\n".join(lines),
                parent=self.root,
            )
            self.отобразитьГлавныйЭкран()

        _pill_button(dlg, "Импортировать выписку", do_import, width=300, height=42, radius=21).pack()

    # ------------------------------------------------------------------
    # Направление 2 (Рис. 3, Рис. 6.2): ИИ-советник и прогноз расходов
    # ------------------------------------------------------------------
    def _open_ai_advisor_dialog(self) -> None:
        if not self.прогнозатор or not self.анализатор:
            self.показатьУведомление("Модуль ИИ-советника не инициализирован.")
            return
        dlg = tk.Toplevel(self.root)
        dlg.title("ИИ-финансовый советник")
        dlg.geometry("390x430")
        dlg.configure(bg=BG_WHITE)

        uid = self._user_id()
        stats = self.контроллер_аналитики.получитьСтатистику(self._selected_period, пользователь_id=uid)
        self.прогнозатор.проанализировать(stats)
        self.анализатор.проанализировать(stats)
        forecast = (stats["расходы"] * Decimal("1.05")).quantize(Decimal("0.01"))
        patterns = self.анализатор.выявитьПаттерны()
        recs = self.прогнозатор.получитьРекомендации() + self.анализатор.получитьРекомендации()

        tk.Label(dlg, text="ИИ-прогноз и рекомендации", font=("Helvetica", 15, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(pady=(14, 4))
        tk.Label(dlg, text=f"Период анализа: {self._selected_period}", font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_MUTED).pack(pady=(0, 12))

        f_box = tk.Frame(dlg, bg="#EFF6FF", padx=14, pady=12)
        f_box.pack(fill="x", padx=16, pady=(0, 10))
        tk.Label(f_box, text="Прогноз расходов на следующий период:", font=("Helvetica", 9), bg="#EFF6FF", fg=BLUE_PRIMARY, anchor="w").pack(fill="x")
        tk.Label(f_box, text=_fmt_byn(forecast), font=("Helvetica", 18, "bold"), bg="#EFF6FF", fg=TEXT_DARK, anchor="w").pack(fill="x")

        tk.Label(dlg, text="Выявленные паттерны:", font=("Helvetica", 11, "bold"), bg=BG_WHITE, fg=TEXT_DARK, anchor="w").pack(fill="x", padx=16, pady=(4, 4))
        if not patterns:
            tk.Label(dlg, text="Недостаточно данных о расходах.", font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_MUTED, anchor="w").pack(fill="x", padx=16)
        else:
            for p in patterns:
                tk.Label(dlg, text=f"• {p}", font=("Helvetica", 10), bg=BG_WHITE, fg=TEXT_DARK, wraplength=340, justify="left", anchor="w").pack(fill="x", padx=16, pady=2)

        tk.Label(dlg, text="Персональные рекомендации:", font=("Helvetica", 11, "bold"), bg=BG_WHITE, fg=TEXT_DARK, anchor="w").pack(fill="x", padx=16, pady=(10, 4))
        for rec in recs:
            card = tk.Frame(dlg, bg=BG_SOFT, padx=10, pady=8)
            card.pack(fill="x", padx=16, pady=3)
            tk.Label(card, text=rec.текст, font=("Helvetica", 9), bg=BG_SOFT, fg=TEXT_DARK, wraplength=330, justify="left", anchor="w").pack(fill="x")

        _pill_button(dlg, "Закрыть", dlg.destroy, width=320, height=40, radius=20).pack(side="bottom", pady=12)

    # ------------------------------------------------------------------
    # Направление 3 (Рис. 3): Семейный бюджет и общие финансовые цели
    # ------------------------------------------------------------------
    def _open_family_budget_dialog(self) -> None:
        if not self.семейный_бюджет:
            self.показатьУведомление("Модуль семейного бюджета не инициализирован.")
            return
        dlg = tk.Toplevel(self.root)
        dlg.title("Режим «Семейный бюджет»")
        dlg.geometry("400x540")
        dlg.configure(bg=BG_WHITE)

        uid = self._user_id()
        my_role = self.семейный_бюджет.получить_роль(uid) if uid else None
        my_rights = my_role.получить_права() if my_role else None

        tk.Label(dlg, text=self.семейный_бюджет.название, font=("Helvetica", 15, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(pady=(12, 2))
        role_txt = f"Ваша роль: {my_role.название_роли}" if my_role else "Вы не состоите в семейной группе"
        tk.Label(dlg, text=role_txt, font=("Helvetica", 9), bg=BG_WHITE, fg=BLUE_PRIMARY).pack(pady=(0, 10))

        # Участники семьи
        m_hdr = tk.Frame(dlg, bg=BG_WHITE)
        m_hdr.pack(fill="x", padx=16, pady=(4, 4))
        tk.Label(m_hdr, text="Участники семьи", font=("Helvetica", 11, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left")

        def add_member_flow():
            if my_rights and not my_rights.может_добавлять_участников:
                messagebox.showwarning("Нет доступа", "Добавлять участников может только Глава семьи.", parent=dlg)
                return
            self._open_add_family_member_dialog(on_done=lambda: (dlg.destroy(), self._open_family_budget_dialog()))

        tk.Button(m_hdr, text="+ Добавить члена семьи", command=add_member_flow, bg=BG_SOFT, fg=BLUE_PRIMARY, font=("Helvetica", 9, "bold"), relief="flat", cursor="hand2").pack(side="right")

        for _pid, (member, role) in self.семейный_бюджет.участники.items():
            rights = role.получить_права()
            r_box = tk.Frame(dlg, bg=BG_SOFT, padx=10, pady=6)
            r_box.pack(fill="x", padx=16, pady=2)
            tk.Label(r_box, text=f"{member.имя} — {role.название_роли}", font=("Helvetica", 10, "bold"), bg=BG_SOFT, fg=TEXT_DARK, anchor="w").pack(fill="x")
            tk.Label(
                r_box,
                text=f"Права: участники={'да' if rights.может_добавлять_участников else 'нет'}, лимиты={'да' if rights.может_редактировать_лимиты else 'нет'}",
                font=("Helvetica", 8),
                bg=BG_SOFT,
                fg=TEXT_MUTED,
                anchor="w",
            ).pack(fill="x")

        # Общие финансовые цели
        g_hdr = tk.Frame(dlg, bg=BG_WHITE)
        g_hdr.pack(fill="x", padx=16, pady=(14, 4))
        tk.Label(g_hdr, text="Общие финансовые цели", font=("Helvetica", 11, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left")
        tk.Button(
            g_hdr,
            text="+ Новая цель",
            command=lambda: self._open_add_goal_dialog(on_done=lambda: (dlg.destroy(), self._open_family_budget_dialog())),
            bg=BG_SOFT,
            fg=BLUE_PRIMARY,
            font=("Helvetica", 9, "bold"),
            relief="flat",
            cursor="hand2",
        ).pack(side="right")

        outer, inner = _scrollable_frame(dlg, bg=BG_WHITE)
        outer.pack(fill="both", expand=True, padx=16, pady=4)

        for goal in self.семейный_бюджет.цели:
            pct = int(goal.накоплено / goal.целевая_сумма * 100) if goal.целевая_сумма > 0 else 0
            g_card = tk.Frame(inner, bg=BG_WHITE, highlightbackground=BORDER_LIGHT, highlightthickness=1, padx=10, pady=8)
            g_card.pack(fill="x", pady=4)
            tk.Label(g_card, text=f"{goal.название} ({pct}%)", font=("Helvetica", 10, "bold"), bg=BG_WHITE, fg=TEXT_DARK, anchor="w").pack(fill="x")
            tk.Label(g_card, text=f"{_fmt_byn(goal.накоплено)} из {_fmt_byn(goal.целевая_сумма)}", font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_MUTED, anchor="w").pack(fill="x", pady=(0, 4))
            _pill_progress(g_card, pct, width=300, height=8, color=GREEN_INCOME, bg=BG_WHITE).pack(anchor="w", pady=(0, 4))
            tk.Button(
                g_card,
                text="+ Пополнить на 100 BYN",
                command=lambda gid=goal.id: (
                    self.семейный_бюджет.пополнить_цель(gid, Decimal("100.00")),
                    dlg.destroy(),
                    self._open_family_budget_dialog(),
                ),
                bg=BG_SOFT,
                fg=GREEN_INCOME,
                font=("Helvetica", 8, "bold"),
                relief="flat",
                cursor="hand2",
            ).pack(anchor="e")

        _pill_button(dlg, "Закрыть", dlg.destroy, width=340, height=40, radius=20).pack(pady=10)

    def _open_add_family_member_dialog(self, on_done: Callable[[], None]) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("Добавить члена семьи")
        dlg.geometry("330x240")
        dlg.configure(bg=BG_WHITE)

        all_users = self.контроллер_пользователей.получитьВсехПользователей()
        candidates = [u for u in all_users if u.id not in self.семейный_бюджет.участники]
        if not candidates:
            tk.Label(dlg, text="Все зарегистрированные пользователи\nуже добавлены в семейный бюджет.", bg=BG_WHITE, fg=TEXT_MUTED).pack(pady=40)
            _pill_button(dlg, "OK", dlg.destroy, width=220, height=38, radius=19).pack()
            return

        tk.Label(dlg, text="Выберите пользователя", bg=BG_WHITE, fg=TEXT_DARK).pack(anchor="w", padx=16, pady=(14, 2))
        u_map = {f"{u.имя} ({u.email})": u for u in candidates}
        u_var = tk.StringVar(value=list(u_map.keys())[0])
        ttk.Combobox(dlg, textvariable=u_var, values=list(u_map.keys()), state="readonly").pack(fill="x", padx=16, pady=(0, 10))

        tk.Label(dlg, text="Роль в семье", bg=BG_WHITE, fg=TEXT_DARK).pack(anchor="w", padx=16, pady=(0, 2))
        r_var = tk.StringVar(value="Член семьи")
        ttk.Combobox(dlg, textvariable=r_var, values=["Член семьи", "Глава семьи"], state="readonly").pack(fill="x", padx=16, pady=(0, 16))

        def do_add():
            user = u_map[u_var.get()]
            role = ГлаваСемьи() if r_var.get() == "Глава семьи" else ЧленСемьиРоль()
            self.семейный_бюджет.добавить_члена_семьи(user, role)
            dlg.destroy()
            on_done()

        _pill_button(dlg, "Добавить в семью", do_add, width=280, height=40, radius=20).pack()

    def _open_add_goal_dialog(self, on_done: Callable[[], None]) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("Новая финансовая цель")
        dlg.geometry("320x240")
        dlg.configure(bg=BG_WHITE)

        tk.Label(dlg, text="Название цели", bg=BG_WHITE, fg=TEXT_DARK).pack(anchor="w", padx=16, pady=(14, 2))
        title_var = tk.StringVar()
        tk.Entry(dlg, textvariable=title_var, bd=1, relief="solid").pack(fill="x", padx=16, ipady=4, pady=(0, 10))

        tk.Label(dlg, text="Целевая сумма (BYN)", bg=BG_WHITE, fg=TEXT_DARK).pack(anchor="w", padx=16, pady=(0, 2))
        sum_var = tk.StringVar(value="1000.00")
        tk.Entry(dlg, textvariable=sum_var, bd=1, relief="solid").pack(fill="x", padx=16, ipady=4, pady=(0, 16))

        def save_goal():
            name = title_var.get().strip()
            if not name:
                messagebox.showerror("Ошибка", "Введите название цели.", parent=dlg)
                return
            try:
                target = _parse_money(sum_var.get())
            except InvalidOperation:
                messagebox.showerror("Ошибка", "Введите корректную сумму от 0.01 BYN.", parent=dlg)
                return
            self.семейный_бюджет.установить_общую_цель(ОбщаяЦель(0, name, target))
            dlg.destroy()
            on_done()

        _pill_button(dlg, "Установить цель", save_goal, width=280, height=40, radius=20).pack()

    # ------------------------------------------------------------------
    # Архив созданных отчётов и экспорт (CSV / TXT)
    # ------------------------------------------------------------------
    def _open_reports_archive_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("Сформированные отчёты")
        dlg.geometry("400x460")
        dlg.configure(bg=BG_WHITE)

        uid = self._user_id()
        tk.Label(dlg, text="Сформированные отчёты", font=("Helvetica", 15, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(pady=(12, 4))
        tk.Label(dlg, text="Все отчёты, сохранённые через сформироватьОтчет()", font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_MUTED).pack(pady=(0, 8))

        outer, inner = _scrollable_frame(dlg, bg=BG_WHITE)
        outer.pack(fill="both", expand=True, padx=14, pady=4)

        reports = self.контроллер_аналитики.получитьОтчеты(пользователь_id=uid)
        if not reports:
            tk.Label(inner, text="Отчётов пока нет. Нажмите «Создать отчёт» на экране Аналитики.", bg=BG_WHITE, fg=TEXT_MUTED, wraplength=340).pack(pady=30)
        else:
            for rep in reports:
                card = tk.Frame(inner, bg=BG_SOFT, padx=12, pady=8)
                card.pack(fill="x", pady=4)
                tk.Label(
                    card,
                    text=f"Отчёт №{rep.id} • {rep.период} ({rep.тип})",
                    font=("Helvetica", 10, "bold"),
                    bg=BG_SOFT,
                    fg=TEXT_DARK,
                    anchor="w",
                ).pack(fill="x")
                tk.Label(
                    card,
                    text=f"{rep.датаНачала.strftime('%d.%m.%Y')} — {rep.датаОкончания.strftime('%d.%m.%Y')} | Итого: {_fmt_byn(rep.сумма)}",
                    font=("Helvetica", 9),
                    bg=BG_SOFT,
                    fg=TEXT_MUTED,
                    anchor="w",
                ).pack(fill="x", pady=(2, 6))

                btn_row = tk.Frame(card, bg=BG_SOFT)
                btn_row.pack(fill="x")

                def do_export(r=rep, ext="txt"):
                    if filedialog is None:
                        return
                    path = filedialog.asksaveasfilename(
                        parent=dlg,
                        defaultextension=f".{ext}",
                        initialfile=f"report_{r.id}_{r.период}.{ext}",
                        filetypes=[(ext.upper(), f"*.{ext}")],
                    )
                    if path:
                        self.контроллер_аналитики.экспортироватьОтчет(r, path)
                        messagebox.showinfo("Экспорт", f"Отчёт сохранён:\n{path}", parent=dlg)

                tk.Button(btn_row, text="Экспорт TXT", command=lambda r=rep: do_export(r, "txt"), bg=BG_WHITE, fg=BLUE_PRIMARY, font=("Helvetica", 8, "bold"), relief="flat", cursor="hand2").pack(side="left", padx=(0, 6))
                tk.Button(btn_row, text="Экспорт CSV", command=lambda r=rep: do_export(r, "csv"), bg=BG_WHITE, fg=GREEN_INCOME, font=("Helvetica", 8, "bold"), relief="flat", cursor="hand2").pack(side="left")

        _pill_button(dlg, "Закрыть", dlg.destroy, width=340, height=40, radius=20).pack(pady=10)

    def _open_notifications_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("Уведомления")
        dlg.geometry("380x420")
        dlg.configure(bg=BG_WHITE)

        uid = self._user_id()
        tk.Label(dlg, text="Уведомления", font=("Helvetica", 15, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(pady=(12, 8))

        outer, inner = _scrollable_frame(dlg, bg=BG_WHITE)
        outer.pack(fill="both", expand=True, padx=14, pady=4)

        notifs = self.контроллер_бюджета.получитьУведомления(пользователь_id=uid)
        if not notifs:
            tk.Label(inner, text="Уведомлений пока нет", bg=BG_WHITE, fg=TEXT_MUTED).pack(pady=30)
        else:
            for n in notifs:
                card_bg = BG_WHITE if n.прочитано else "#EFF6FF"
                card = tk.Frame(inner, bg=card_bg, highlightbackground=BORDER_LIGHT, highlightthickness=1, padx=10, pady=8)
                card.pack(fill="x", pady=4)
                status = "Прочитано" if n.прочитано else "Новое"
                tk.Label(card, text=f"{n.дата.strftime('%d.%m.%Y')} • {n.тип} • {status}", font=("Helvetica", 8, "bold"), bg=card_bg, fg=TEXT_MUTED, anchor="w").pack(fill="x")
                tk.Label(card, text=n.текст, font=("Helvetica", 10), bg=card_bg, fg=TEXT_DARK, wraplength=310, justify="left", anchor="w").pack(fill="x", pady=(2, 4))
                if not n.прочитано:
                    tk.Button(
                        card,
                        text="Отметить прочитанным",
                        command=lambda nid=n.id: (
                            self.контроллер_бюджета.отметитьУведомлениеПрочитанным(nid),
                            dlg.destroy(),
                            self._open_notifications_dialog(),
                            self.отобразитьГлавныйЭкран(),
                        ),
                        bg=BLUE_PRIMARY,
                        fg="#FFFFFF",
                        font=("Helvetica", 8, "bold"),
                        relief="flat",
                        cursor="hand2",
                    ).pack(anchor="e")

        _pill_button(dlg, "Закрыть", dlg.destroy, width=320, height=40, radius=20).pack(pady=10)

    # ------------------------------------------------------------------
    # Рис. 7.2 — Главный экран (Дашборд)
    # ------------------------------------------------------------------
    def отобразитьГлавныйЭкран(self) -> None:
        self.автомат.перейти(СостояниеUI.ГЛАВНЫЙ_ЭКРАН)
        self._clear()

        uid = self._user_id()
        стат = self.контроллер_аналитики.получитьСтатистику("месяц", пользователь_id=uid)
        лимиты = self.контроллер_бюджета.получитьЛимиты(пользователь_id=uid)
        общий_лимит = next((l.сумма for l in лимиты if l.категория == "Общий"), Decimal("3000.00"))
        потрачено = стат["расходы"]
        процент = int((потрачено / общий_лимит * 100)) if общий_лимит > 0 else 0
        unread = sum(1 for n in self.контроллер_бюджета.получитьУведомления(пользователь_id=uid) if not n.прочитано)

        body = tk.Frame(self.container, bg=BG_WHITE, padx=20, pady=12)
        body.pack(fill="both", expand=True)

        # Верхняя строка: Личный Бюджет + колокольчик + профиль
        top = tk.Frame(body, bg=BG_WHITE)
        top.pack(fill="x", pady=(4, 10))
        tk.Label(top, text="Личный Бюджет", font=("Helvetica", 18, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left", expand=True)

        bell = tk.Canvas(top, width=36, height=34, bg=BG_WHITE, highlightthickness=0, cursor="hand2")
        bell.create_oval(2, 2, 32, 32, fill=BG_SOFT, outline="")
        bell.create_text(17, 17, text="🔔", font=("Helvetica", 13), fill="#0D2B6B")
        if unread > 0:
            bell.create_oval(20, 1, 35, 16, fill=RED_ALERT, outline=BG_WHITE, width=1)
            bell.create_text(27.5, 8.5, text=str(min(unread, 9)), font=("Helvetica", 8, "bold"), fill="#FFFFFF")
        bell.pack(side="right", padx=(0, 6))
        bell.bind("<Button-1>", lambda _e: self._open_notifications_dialog())

        avatar = tk.Canvas(top, width=34, height=34, bg=BG_WHITE, highlightthickness=0, cursor="hand2")
        avatar.create_oval(2, 2, 32, 32, fill=BG_SOFT, outline="")
        avatar.create_text(17, 17, text="👤", font=("Helvetica", 14), fill="#0D2B6B")
        avatar.pack(side="right")
        avatar.bind("<Button-1>", lambda _e: self._show_settings_dialog())

        user = self.контроллер_пользователей.текущий_пользователь
        if user:
            tk.Label(body, text=user.имя, font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_MUTED, anchor="w").pack(fill="x")

        tk.Label(body, text="Баланс:", font=("Helvetica", 18, "bold"), bg=BG_WHITE, fg=TEXT_DARK, anchor="w").pack(fill="x")
        tk.Label(body, text=_fmt_byn(стат["баланс"]), font=("Helvetica", 23, "bold"), bg=BG_WHITE, fg=TEXT_DARK, anchor="w").pack(fill="x", pady=(0, 12))

        # Серая карточка лимита и мини-аналитики (кликабельна -> Аналитика)
        card = tk.Frame(body, bg=BG_SOFT, padx=14, pady=12, cursor="hand2")
        card.pack(fill="x", pady=(0, 12))

        card_top = tk.Frame(card, bg=BG_SOFT)
        card_top.pack(fill="x")

        left_col = tk.Frame(card_top, bg=BG_SOFT)
        left_col.pack(side="left", fill="y")
        tk.Label(left_col, text="Лимит месяца:", font=("Helvetica", 10), bg=BG_SOFT, fg=TEXT_MUTED, anchor="w").pack(fill="x")
        tk.Label(left_col, text=_fmt_byn(общий_лимит), font=("Helvetica", 12, "bold"), bg=BG_SOFT, fg=TEXT_DARK, anchor="w").pack(fill="x", pady=(0, 6))
        tk.Label(left_col, text="Потрачено:", font=("Helvetica", 10), bg=BG_SOFT, fg=TEXT_MUTED, anchor="w").pack(fill="x")
        tk.Label(
            left_col,
            text=f"{_fmt_byn(потрачено)} ({процент}%)",
            font=("Helvetica", 11, "bold"),
            bg=BG_SOFT,
            fg=RED_ALERT if процент > 100 else TEXT_DARK,
            anchor="w",
        ).pack(fill="x")

        right_col = tk.Frame(card_top, bg=BG_SOFT)
        right_col.pack(side="right", fill="y")
        tk.Label(right_col, text="Аналитика за месяц", font=("Helvetica", 10, "bold"), bg=BG_SOFT, fg=TEXT_DARK).pack(anchor="e", pady=(0, 6))

        mini = tk.Canvas(right_col, width=136, height=44, bg=BG_SOFT, highlightthickness=0, cursor="hand2")
        mini.pack(anchor="e")
        bars = [14, 10, 30, 14, 22, 34, 18, 32, 16, 26]
        for i, h in enumerate(bars):
            x = 4 + i * 13
            color = BLUE_PRIMARY if i in (2, 4, 6, 7) else "#D4DCEB"
            mini.create_rectangle(x, 42 - h, x + 8, 42, fill=color, outline="")

        pb_wrap = tk.Frame(card, bg=BG_SOFT)
        pb_wrap.pack(fill="x", pady=(10, 0))
        _pill_progress(
            pb_wrap,
            процент,
            width=344,
            height=10,
            color=RED_ALERT if процент > 100 else BLUE_PRIMARY,
            bg=BG_SOFT,
        ).pack()

        for w in (card, card_top, left_col, right_col, mini):
            w.bind("<Button-1>", lambda _e: self.отобразитьОтчет())

        # Кнопки + Доход и - Расход
        btn_row = tk.Frame(body, bg=BG_WHITE)
        btn_row.pack(fill="x", pady=(0, 10))
        _pill_button(
            btn_row,
            "+ Доход",
            lambda: self.открытьФормуТранзакции("доход"),
            bg=BLUE_PRIMARY,
            fg="#FFFFFF",
            width=178,
            height=44,
            radius=12,
        ).pack(side="left", expand=True, padx=(0, 6))
        _pill_button(
            btn_row,
            "- Расход",
            lambda: self.открытьФормуТранзакции("расход"),
            bg=BG_SOFT,
            fg=TEXT_DARK,
            width=178,
            height=44,
            radius=12,
        ).pack(side="left", expand=True, padx=(6, 0))

        # Компактные быстрые действия (Импорт из банка, Семейный бюджет, Отчёты)
        quick = tk.Frame(body, bg=BG_WHITE)
        quick.pack(fill="x", pady=(0, 14))
        for lbl, cmd in (
            ("🏦 Банк", self._open_bank_import_dialog),
            ("📄 Отчёты", self._open_reports_archive_dialog),
            ("👨‍👩‍👧 Семья", self._open_family_budget_dialog),
        ):
            tk.Button(
                quick,
                text=lbl,
                command=cmd,
                bg=BG_SOFT,
                fg=BLUE_PRIMARY,
                font=("Helvetica", 9, "bold"),
                relief="flat",
                cursor="hand2",
                pady=5,
            ).pack(side="left", expand=True, fill="x", padx=3)

        # Последние операции
        sec = tk.Frame(body, bg=BG_WHITE)
        sec.pack(fill="x", pady=(0, 6))
        tk.Label(sec, text="Последние операции:", font=("Helvetica", 12, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left")
        all_lbl = tk.Label(sec, text="Все операции >", font=("Helvetica", 10, "bold"), bg=BG_WHITE, fg=BLUE_PRIMARY, cursor="hand2")
        all_lbl.pack(side="right")
        all_lbl.bind("<Button-1>", lambda _e: self.отобразитьИсториюОпераций())

        txs = self.контроллер_транзакций.получитьТранзакции("все", пользователь_id=uid)[:4]
        for tx in txs:
            row = tk.Frame(body, bg=BG_WHITE, pady=5)
            row.pack(fill="x")
            _circle_badge(row, tx.категория, size=36, parent_bg=BG_WHITE).pack(side="left", padx=(0, 12))
            mid = tk.Frame(row, bg=BG_WHITE)
            mid.pack(side="left", fill="x", expand=True)
            tk.Label(mid, text=tx.категория or "Операция", font=("Helvetica", 11, "bold"), bg=BG_WHITE, fg=TEXT_DARK, anchor="w").pack(fill="x")
            tk.Label(mid, text=_format_ru_date(tx.дата), font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_MUTED, anchor="w").pack(fill="x")
            sign = "+" if tx.тип == "доход" else "-"
            fg = GREEN_INCOME if tx.тип == "доход" else TEXT_DARK
            tk.Label(row, text=f"{sign}{_fmt_byn(tx.сумма)}", font=("Helvetica", 11, "bold"), bg=BG_WHITE, fg=fg).pack(side="right")
            tk.Frame(body, bg="#F1F5F9", height=1).pack(fill="x")

        self._build_bottom_nav("Главная")

    # ------------------------------------------------------------------
    # Рис. 7.3 — Экран добавления финансовой транзакции
    # ------------------------------------------------------------------
    def открытьФормуТранзакции(self, тип_по_умолчанию: str = "расход") -> None:
        self.автомат.перейти(СостояниеUI.ЭКРАН_ДОБАВЛЕНИЯ_ТРАНЗАКЦИИ)
        self._clear()

        page = tk.Frame(self.container, bg=BG_WHITE, padx=22, pady=16)
        page.pack(fill="both", expand=True)

        hdr = tk.Frame(page, bg=BG_WHITE)
        hdr.pack(fill="x", pady=(6, 16))
        tk.Label(hdr, text="Добавить транзакцию", font=("Helvetica", 17, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left", expand=True)
        close_btn = tk.Canvas(hdr, width=32, height=32, bg=BG_WHITE, highlightthickness=0, cursor="hand2")
        close_btn.create_oval(2, 2, 30, 30, fill=BG_SOFT, outline="")
        close_btn.create_text(16, 16, text="✕", font=("Helvetica", 11, "bold"), fill=TEXT_DARK)
        close_btn.pack(side="right")
        close_btn.bind("<Button-1>", lambda _e: self.отобразитьГлавныйЭкран())

        state = {"type": тип_по_умолчанию}
        seg_holder = tk.Frame(page, bg=BG_WHITE)
        seg_holder.pack(pady=(0, 24))

        cat_var = tk.StringVar()

        def update_categories() -> None:
            cats = [
                c.название
                for c in self.контроллер_транзакций.получитьКатегории(
                    state["type"], пользователь_id=self._user_id()
                )
            ]
            if not cats:
                cats = ["Продукты", "Транспорт", "Жильё", "Развлечения"] if state["type"] == "расход" else ["Зарплата", "Подработка"]
            cat_combo["values"] = cats
            if cat_var.get() not in cats:
                cat_var.set(cats[0])

        def render_seg() -> None:
            for w in seg_holder.winfo_children():
                w.destroy()
            _segmented_control(
                seg_holder,
                [("Расход", "расход"), ("Доход", "доход")],
                state["type"],
                on_switch_type,
                width=360,
                height=42,
            ).pack()

        def on_switch_type(new_t: str) -> None:
            state["type"] = new_t
            render_seg()
            update_categories()

        render_seg()

        tk.Label(page, text="Сумма (например: 0.01, 0.10, 12.50)", font=("Helvetica", 10), bg=BG_WHITE, fg=TEXT_MUTED).pack()
        sum_row = tk.Frame(page, bg=BG_WHITE)
        sum_row.pack(pady=(6, 26))
        amount_var = tk.StringVar(value="0.00")
        amount_entry = tk.Entry(
            sum_row,
            textvariable=amount_var,
            font=("Helvetica", 28, "bold"),
            fg=TEXT_DARK,
            bg=BG_WHITE,
            width=9,
            justify="right",
            bd=0,
            highlightthickness=0,
        )
        amount_entry.pack(side="left")
        amount_entry.bind("<FocusIn>", lambda _e: amount_var.set("") if amount_var.get().strip() in ("0.00", "0,00", "0") else None)
        amount_entry.bind("<FocusOut>", lambda _e: amount_var.set("0.00") if not amount_var.get().strip() else None)
        tk.Label(sum_row, text=" BYN", font=("Helvetica", 28, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left")

        card = tk.Frame(page, bg=BG_WHITE, highlightbackground=BORDER_LIGHT, highlightthickness=1, padx=14, pady=8)
        card.pack(fill="x", pady=(0, 20))

        r1 = tk.Frame(card, bg=BG_WHITE, pady=10)
        r1.pack(fill="x")
        tk.Label(r1, text="🏷", font=("Helvetica", 13), bg=BG_WHITE, fg=BLUE_PRIMARY).pack(side="left", padx=(0, 8))
        tk.Label(r1, text="Категория", font=("Helvetica", 11, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left")
        tk.Button(
            r1,
            text="+",
            command=lambda: self._open_add_category_dialog(default_type=state["type"], on_done=update_categories),
            bg=BG_SOFT,
            fg=BLUE_PRIMARY,
            font=("Helvetica", 10, "bold"),
            relief="flat",
            width=2,
            cursor="hand2",
        ).pack(side="right", padx=(6, 0))
        cat_combo = ttk.Combobox(r1, textvariable=cat_var, state="readonly", width=15, font=("Helvetica", 10))
        cat_combo.pack(side="right")
        update_categories()

        tk.Frame(card, bg=BORDER_LIGHT, height=1).pack(fill="x")

        r2 = tk.Frame(card, bg=BG_WHITE, pady=10)
        r2.pack(fill="x")
        tk.Label(r2, text="✎", font=("Helvetica", 13), bg=BG_WHITE, fg=BLUE_PRIMARY).pack(side="left", padx=(0, 8))
        tk.Label(r2, text="Комментарий", font=("Helvetica", 11, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left")
        comment_var = tk.StringVar()
        tk.Entry(r2, textvariable=comment_var, font=("Helvetica", 10), bg=BG_SOFT, fg=TEXT_DARK, width=18, bd=0, highlightthickness=0).pack(side="right", ipady=4, ipadx=4)

        tk.Frame(card, bg=BORDER_LIGHT, height=1).pack(fill="x")

        r3 = tk.Frame(card, bg=BG_WHITE, pady=10)
        r3.pack(fill="x")
        tk.Label(r3, text="📅", font=("Helvetica", 13), bg=BG_WHITE, fg=BLUE_PRIMARY).pack(side="left", padx=(0, 8))
        tk.Label(r3, text="Дата", font=("Helvetica", 11, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left")
        date_var = tk.StringVar(value=date.today().strftime("%d.%m.%Y"))
        tk.Entry(r3, textvariable=date_var, font=("Helvetica", 10), bg=BG_SOFT, fg=TEXT_DARK, width=14, justify="right", bd=0, highlightthickness=0).pack(side="right", ipady=4, ipadx=4)

        def on_save() -> None:
            try:
                amount = _parse_money(amount_var.get())
            except InvalidOperation:
                self.показатьУведомление(
                    "Введите корректную сумму от 0.01 BYN (например 0.01, 0.10 или 12.50).",
                    "Ошибка ввода",
                )
                return

            raw_date = date_var.get().strip()
            try:
                if "." in raw_date:
                    d, m, y = raw_date.split(".")
                    tx_date = date(int(y), int(m), int(d))
                else:
                    tx_date = date.fromisoformat(raw_date)
            except ValueError:
                self.показатьУведомление("Введите дату в формате ДД.ММ.ГГГГ.", "Ошибка ввода")
                return

            _, уведомление = self.контроллер_транзакций.добавитьТранзакцию(
                сумма=amount,
                категория=cat_var.get(),
                комментарий=comment_var.get().strip(),
                тип=state["type"],
                дата_операции=tx_date,
                пользователь_id=self._user_id(),
            )
            if уведомление:
                self.показатьУведомление(уведомление.текст, "Превышение лимита!")
            else:
                messagebox.showinfo("Успех", f"Транзакция на {_fmt_byn(amount)} сохранена.", parent=self.root)
            self.отобразитьГлавныйЭкран()

        _pill_button(page, "Сохранить", on_save, width=360, height=50, radius=25).pack(side="bottom", pady=16)

    # ------------------------------------------------------------------
    # Рис. 7.4 — Экран управления лимитами бюджета
    # ------------------------------------------------------------------
    def отобразитьЛимиты(self) -> None:
        self.автомат.перейти(СостояниеUI.ЭКРАН_УПРАВЛЕНИЯ_ЛИМИТАМИ)
        self._clear()

        uid = self._user_id()
        лимиты = self.контроллер_бюджета.получитьЛимиты(пользователь_id=uid)

        page = tk.Frame(self.container, bg=BG_WHITE, padx=20, pady=14)
        page.pack(fill="both", expand=True)

        hdr = tk.Frame(page, bg=BG_WHITE)
        hdr.pack(fill="x", pady=(4, 10))
        back = tk.Label(hdr, text="←", font=("Helvetica", 18), bg=BG_WHITE, fg=TEXT_DARK, cursor="hand2")
        back.pack(side="left")
        back.bind("<Button-1>", lambda _e: self.отобразитьГлавныйЭкран())
        tk.Label(hdr, text="Управление лимитами", font=("Helvetica", 16, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left", expand=True)
        gear = tk.Label(hdr, text="⚙", font=("Helvetica", 16), bg=BG_WHITE, fg=TEXT_DARK, cursor="hand2")
        gear.pack(side="right")
        gear.bind("<Button-1>", lambda _e: self._open_limit_dialog("Общий", Decimal("3000.00"), "месяц"))

        tk.Label(
            page,
            text="Настройте лимиты для ваших расходов\n(неделя, месяц или год)",
            font=("Helvetica", 10),
            bg=BG_WHITE,
            fg=TEXT_MUTED,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(0, 10))

        outer, inner = _scrollable_frame(page, bg=BG_WHITE)
        outer.pack(fill="both", expand=True, pady=(0, 8))

        for lim in лимиты:
            стат = self.контроллер_аналитики.получитьСтатистику(lim.период, пользователь_id=uid)
            spent = (
                стат["расходы"]
                if lim.категория == "Общий"
                else стат["по_категориям"].get(lim.категория, Decimal("0.00"))
            )
            pct = int(spent / lim.сумма * 100) if lim.сумма > 0 else 0

            card = tk.Frame(inner, bg=BG_WHITE, highlightbackground=BORDER_LIGHT, highlightthickness=1, padx=14, pady=12)
            card.pack(fill="x", pady=6)

            _circle_badge(card, lim.категория, size=46, parent_bg=BG_WHITE).pack(side="left", padx=(0, 12))

            right = tk.Frame(card, bg=BG_WHITE)
            right.pack(side="left", fill="both", expand=True)

            tk.Label(right, text=f"{lim.категория} ({lim.период})", font=("Helvetica", 11, "bold"), bg=BG_WHITE, fg=TEXT_DARK, anchor="w").pack(fill="x")
            tk.Label(right, text=f"{_fmt_byn(spent)} / {_fmt_byn(lim.сумма)}", font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_MUTED, anchor="w").pack(fill="x", pady=(0, 4))

            bar_row = tk.Frame(right, bg=BG_WHITE)
            bar_row.pack(fill="x")
            _pill_progress(bar_row, pct, width=185, height=9, color=RED_ALERT if pct > 100 else BLUE_PRIMARY, bg=BG_WHITE).pack(side="left", pady=4)
            tk.Label(bar_row, text=f"{pct}%", font=("Helvetica", 10, "bold"), bg=BG_WHITE, fg=RED_ALERT if pct > 100 else BLUE_PRIMARY).pack(side="right")

            _pill_button(
                right,
                "Изменить",
                lambda c=lim.категория, a=lim.сумма, p=lim.период: self._open_limit_dialog(c, a, p),
                bg=BG_WHITE,
                fg=BLUE_PRIMARY,
                outline=BORDER_LIGHT,
                width=92,
                height=26,
                radius=13,
                font=("Helvetica", 9, "bold"),
            ).pack(anchor="e", pady=(6, 0))

        _pill_button(
            page,
            "+ Добавить лимит",
            lambda: self._open_limit_dialog("", Decimal("500.00"), "месяц"),
            width=360,
            height=48,
            radius=24,
        ).pack(side="bottom", pady=10)

    def _open_limit_dialog(self, default_cat: str, default_amount: Decimal, default_period: str = "месяц") -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("Настройка лимита")
        dlg.geometry("330x290")
        dlg.configure(bg=BG_WHITE)

        tk.Label(dlg, text="Категория (или «Общий»)", bg=BG_WHITE, fg=TEXT_DARK).pack(anchor="w", padx=16, pady=(14, 2))
        cat_var = tk.StringVar(value=default_cat or "Продукты")
        cats = ["Общий"] + [
            c.название
            for c in self.контроллер_транзакций.получитьКатегории("расход", пользователь_id=self._user_id())
        ]
        ttk.Combobox(dlg, textvariable=cat_var, values=cats).pack(fill="x", padx=16, pady=(0, 10))

        tk.Label(dlg, text="Период", bg=BG_WHITE, fg=TEXT_DARK).pack(anchor="w", padx=16, pady=(0, 2))
        period_var = tk.StringVar(value=default_period)
        ttk.Combobox(dlg, textvariable=period_var, values=["неделя", "месяц", "год"], state="readonly").pack(fill="x", padx=16, pady=(0, 10))

        tk.Label(dlg, text="Сумма лимита (BYN)", bg=BG_WHITE, fg=TEXT_DARK).pack(anchor="w", padx=16, pady=(0, 2))
        amt_var = tk.StringVar(value=f"{default_amount:.2f}")
        tk.Entry(dlg, textvariable=amt_var, bd=1, relief="solid").pack(fill="x", padx=16, ipady=4, pady=(0, 16))

        def save_lim() -> None:
            try:
                val = _parse_money(amt_var.get())
            except InvalidOperation:
                messagebox.showerror("Ошибка", "Введите корректную сумму от 0.01 BYN.", parent=dlg)
                return
            self.контроллер_бюджета.установитьЛимит(
                val,
                период=period_var.get(),
                категория=cat_var.get().strip() or "Общий",
                пользователь_id=self._user_id(),
            )
            dlg.destroy()
            self.отобразитьЛимиты()

        _pill_button(dlg, "Сохранить", save_lim, width=280, height=40, radius=20).pack(pady=4)

    # ------------------------------------------------------------------
    # Рис. 7.5 — Экран аналитики и СОЗДАНИЯ ОТЧЁТА + ИИ-прогноз
    # ------------------------------------------------------------------
    def отобразитьОтчет(self) -> None:
        self.автомат.перейти(СостояниеUI.ЭКРАН_АНАЛИТИКИ)
        self._clear()

        uid = self._user_id()
        отчет = self.контроллер_аналитики.сформироватьОтчет(
            период=self._selected_period,
            тип=self._report_type,
            пользователь_id=uid,
            сохранить_в_бд=False,
        )

        page = tk.Frame(self.container, bg=BG_WHITE, padx=20, pady=10)
        page.pack(fill="both", expand=True)

        hdr = tk.Frame(page, bg=BG_WHITE)
        hdr.pack(fill="x", pady=(4, 8))
        back = tk.Label(hdr, text="←", font=("Helvetica", 18), bg=BG_WHITE, fg=TEXT_DARK, cursor="hand2")
        back.pack(side="left")
        back.bind("<Button-1>", lambda _e: self.отобразитьГлавныйЭкран())
        tk.Label(hdr, text="Аналитика", font=("Helvetica", 16, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left", expand=True)
        toggle_type_lbl = tk.Label(
            hdr,
            text="Расходы ⇄" if self._report_type == "расход" else "Доходы ⇄",
            font=("Helvetica", 9, "bold"),
            bg=BG_SOFT,
            fg=BLUE_PRIMARY,
            padx=8,
            pady=4,
            cursor="hand2",
        )
        toggle_type_lbl.pack(side="right")
        toggle_type_lbl.bind("<Button-1>", lambda _e: self._toggle_report_type())

        _segmented_control(
            page,
            [("Неделя", "неделя"), ("Месяц", "месяц"), ("Год", "год")],
            self._selected_period,
            self._switch_report_period,
            width=364,
            height=36,
        ).pack(pady=(0, 6))

        canvas = tk.Canvas(page, width=168, height=168, bg=BG_WHITE, highlightthickness=0)
        canvas.pack(pady=2)
        items = sorted(отчет.данные_по_категориям.items(), key=lambda kv: kv[1], reverse=True)
        total = отчет.сумма
        if total > 0:
            start_angle = 90.0
            for idx, (cat, val) in enumerate(items):
                extent = float(val / total * Decimal("360"))
                color = CHART_COLORS[idx % len(CHART_COLORS)]
                canvas.create_arc(
                    10, 10, 158, 158, start=start_angle, extent=-extent, fill=color, outline=BG_WHITE, width=3
                )
                start_angle -= extent
            canvas.create_oval(46, 46, 122, 122, fill=BG_WHITE, outline=BG_WHITE)
            canvas.create_text(84, 84, text="100%", font=("Helvetica", 14, "bold"), fill=TEXT_DARK)
        else:
            canvas.create_oval(16, 16, 152, 152, outline=BORDER_LIGHT, width=16)
            canvas.create_text(84, 84, text="0%", font=("Helvetica", 13, "bold"), fill=TEXT_MUTED)

        leg = tk.Frame(page, bg=BG_WHITE)
        leg.pack(fill="x", pady=(2, 6))
        for idx, (cat, val) in enumerate(items[:4]):
            pct = int(val / total * 100) if total > 0 else 0
            cell = tk.Frame(leg, bg=BG_WHITE)
            cell.grid(row=idx // 2, column=idx % 2, sticky="w", padx=12, pady=2)
            sq = tk.Canvas(cell, width=14, height=14, bg=BG_WHITE, highlightthickness=0)
            _draw_round_rect(sq, 1, 1, 13, 13, r=3, fill=CHART_COLORS[idx % len(CHART_COLORS)], outline="")
            sq.pack(side="left", padx=(0, 6))
            tk.Label(cell, text=f"{cat} {pct}%", font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left")

        tot_box = tk.Frame(page, bg=BG_SOFT, padx=14, pady=8)
        tot_box.pack(fill="x", pady=(2, 6))
        tot_lbl = "Всего потрачено:" if self._report_type == "расход" else "Всего получено:"
        tk.Label(tot_box, text=tot_lbl, font=("Helvetica", 9), bg=BG_SOFT, fg=TEXT_MUTED, anchor="w").pack(fill="x")
        tk.Label(tot_box, text=_fmt_byn(total), font=("Helvetica", 15, "bold"), bg=BG_SOFT, fg=TEXT_DARK, anchor="w").pack(fill="x")

        # Панель действий отчёта: Создать отчёт, Архив/Экспорт, ИИ-прогноз
        act_row = tk.Frame(page, bg=BG_WHITE)
        act_row.pack(fill="x", pady=(2, 6))

        def create_and_save_report():
            saved = self.контроллер_аналитики.сформироватьОтчет(
                период=self._selected_period,
                тип=self._report_type,
                пользователь_id=uid,
                сохранить_в_бд=True,
            )
            messagebox.showinfo(
                "Отчёт создан",
                f"Отчёт №{saved.id} успешно сформирован и сохранён в базе данных!\n"
                f"Период: {saved.период} ({saved.датаНачала.strftime('%d.%m.%Y')} — {saved.датаОкончания.strftime('%d.%m.%Y')})\n"
                f"Тип: {saved.тип}\nИтого: {_fmt_byn(saved.сумма)}",
                parent=self.root,
            )

        tk.Button(act_row, text="📄 Создать отчёт", command=create_and_save_report, bg=BLUE_PRIMARY, fg="#FFFFFF", font=("Helvetica", 9, "bold"), relief="flat", cursor="hand2", pady=5).pack(side="left", expand=True, fill="x", padx=(0, 3))
        tk.Button(act_row, text="📂 Архив", command=self._open_reports_archive_dialog, bg=BG_SOFT, fg=TEXT_DARK, font=("Helvetica", 9, "bold"), relief="flat", cursor="hand2", pady=5).pack(side="left", expand=True, fill="x", padx=3)
        tk.Button(act_row, text="🤖 ИИ-прогноз", command=self._open_ai_advisor_dialog, bg="#EFF6FF", fg=BLUE_PRIMARY, font=("Helvetica", 9, "bold"), relief="flat", cursor="hand2", pady=5).pack(side="left", expand=True, fill="x", padx=(3, 0))

        sec_lbl = "Расходы по категориям" if self._report_type == "расход" else "Доходы по категориям"
        tk.Label(page, text=sec_lbl, font=("Helvetica", 11, "bold"), bg=BG_WHITE, fg=TEXT_DARK, anchor="w").pack(fill="x", pady=(2, 2))

        outer, inner = _scrollable_frame(page, bg=BG_WHITE)
        outer.pack(fill="both", expand=True, pady=(0, 6))

        sign = "-" if self._report_type == "расход" else "+"
        val_color = TEXT_DARK if self._report_type == "расход" else GREEN_INCOME
        for idx, (cat, val) in enumerate(items):
            pct = int(val / total * 100) if total > 0 else 0
            color = CHART_COLORS[idx % len(CHART_COLORS)]
            row = tk.Frame(inner, bg=BG_WHITE, pady=3)
            row.pack(fill="x")
            dot = tk.Canvas(row, width=16, height=16, bg=BG_WHITE, highlightthickness=0)
            dot.create_oval(2, 2, 14, 14, fill=color, outline="")
            dot.pack(side="left", padx=(0, 8))
            tk.Label(row, text=cat, font=("Helvetica", 10), bg=BG_WHITE, fg=TEXT_DARK, width=12, anchor="w").pack(side="left")
            _pill_progress(row, pct, width=95, height=9, color=color, bg=BG_WHITE).pack(side="left", padx=4)
            tk.Label(row, text=f"{sign}{_fmt_byn(val)}", font=("Helvetica", 10, "bold"), bg=BG_WHITE, fg=val_color).pack(side="right")

        _pill_button(page, "Назад", self.отобразитьГлавныйЭкран, width=360, height=44, radius=22).pack(side="bottom", pady=6)

    def _switch_report_period(self, период: str) -> None:
        self._selected_period = период
        self.отобразитьОтчет()

    def _toggle_report_type(self) -> None:
        self._report_type = "доход" if self._report_type == "расход" else "расход"
        self.отобразитьОтчет()

    # ------------------------------------------------------------------
    # Рис. 7.6 — История операций
    # ------------------------------------------------------------------
    def отобразитьИсториюОпераций(self) -> None:
        self.автомат.перейти(СостояниеUI.ЭКРАН_ИСТОРИИ_ОПЕРАЦИЙ)
        self._clear()

        uid = self._user_id()
        page = tk.Frame(self.container, bg=BG_WHITE, padx=20, pady=12)
        page.pack(fill="both", expand=True)

        hdr = tk.Frame(page, bg=BG_WHITE)
        hdr.pack(fill="x", pady=(4, 10))
        back = tk.Label(hdr, text="←", font=("Helvetica", 18), bg=BG_WHITE, fg=TEXT_DARK, cursor="hand2")
        back.pack(side="left")
        back.bind("<Button-1>", lambda _e: self.отобразитьГлавныйЭкран())
        tk.Label(hdr, text="История операций", font=("Helvetica", 16, "bold"), bg=BG_WHITE, fg=TEXT_DARK).pack(side="left", expand=True)
        search_btn = tk.Label(hdr, text="🔍", font=("Helvetica", 14), bg=BG_WHITE, fg=TEXT_DARK, cursor="hand2")
        search_btn.pack(side="right")
        search_btn.bind("<Button-1>", lambda _e: self._toggle_search())

        if self._show_search:
            s_var = tk.StringVar(value=self._history_search)
            s_entry = tk.Entry(page, textvariable=s_var, font=("Helvetica", 10), bg=BG_SOFT, bd=0)
            s_entry.pack(fill="x", ipady=6, pady=(0, 8))
            s_entry.bind("<Return>", lambda _e: self._apply_search(s_var.get()))

        _segmented_control(
            page,
            [("Все", "все"), ("Расходы", "расход"), ("Доходы", "доход")],
            self._history_filter,
            self._set_history_filter,
            width=364,
            height=36,
        ).pack(pady=(0, 6))

        p_row = tk.Frame(page, bg=BG_WHITE)
        p_row.pack(fill="x", pady=(0, 8))
        for p_lbl, p_val in (("Все даты", "все"), ("Неделя", "неделя"), ("Месяц", "месяц"), ("Год", "год")):
            active = self._history_period == p_val
            lbl = tk.Label(
                p_row,
                text=p_lbl,
                font=("Helvetica", 9, "bold" if active else "normal"),
                bg="#EFF6FF" if active else BG_SOFT,
                fg=BLUE_PRIMARY if active else TEXT_MUTED,
                padx=8,
                pady=3,
                cursor="hand2",
            )
            lbl.pack(side="left", expand=True, fill="x", padx=2)
            lbl.bind("<Button-1>", lambda _e, v=p_val: self._set_history_period(v))

        txs = self.контроллер_транзакций.получитьТранзакции(self._history_period, пользователь_id=uid)
        if self._history_filter != "все":
            txs = [t for t in txs if t.тип == self._history_filter]
        if self._history_search:
            q = self._history_search.lower()
            txs = [t for t in txs if q in t.категория.lower() or q in t.комментарий.lower()]

        outer, inner = _scrollable_frame(page, bg=BG_WHITE)
        outer.pack(fill="both", expand=True, pady=(0, 8))

        if not txs:
            tk.Label(inner, text="Операции не найдены", bg=BG_WHITE, fg=TEXT_MUTED).pack(pady=30)
        else:
            last_date = None
            for tx in txs:
                if tx.дата != last_date:
                    last_date = tx.дата
                    tk.Label(
                        inner,
                        text=_format_ru_date(tx.дата),
                        font=("Helvetica", 11, "bold"),
                        bg=BG_WHITE,
                        fg=TEXT_DARK,
                        anchor="w",
                    ).pack(fill="x", pady=(8, 4))

                row = tk.Frame(inner, bg=BG_WHITE, pady=4)
                row.pack(fill="x")
                _circle_badge(row, tx.категория, size=38, parent_bg=BG_WHITE).pack(side="left", padx=(0, 12))
                mid = tk.Frame(row, bg=BG_WHITE)
                mid.pack(side="left", fill="x", expand=True)
                tk.Label(mid, text=tx.категория, font=("Helvetica", 11, "bold"), bg=BG_WHITE, fg=TEXT_DARK, anchor="w").pack(fill="x")
                sub = tx.комментарий if tx.комментарий else tx.дата.strftime("%d.%m.%Y")
                tk.Label(mid, text=sub, font=("Helvetica", 9), bg=BG_WHITE, fg=TEXT_MUTED, anchor="w").pack(fill="x")
                sign = "+" if tx.тип == "доход" else "-"
                fg = GREEN_INCOME if tx.тип == "доход" else TEXT_DARK
                tk.Label(row, text=f"{sign}{_fmt_byn(tx.сумма)}", font=("Helvetica", 10, "bold"), bg=BG_WHITE, fg=fg).pack(side="right", padx=(6, 0))
                del_lbl = tk.Label(row, text="✕", font=("Helvetica", 9), bg=BG_WHITE, fg="#9CA3AF", cursor="hand2")
                del_lbl.pack(side="right", padx=4)
                del_lbl.bind("<Button-1>", lambda _e, tid=tx.id: self._delete_tx(tid))

        _pill_button(page, "Подробнее", self.отобразитьОтчет, width=360, height=46, radius=23).pack(side="bottom", pady=8)

    def _toggle_search(self) -> None:
        self._show_search = not self._show_search
        if not self._show_search:
            self._history_search = ""
        self.отобразитьИсториюОпераций()

    def _apply_search(self, query: str) -> None:
        self._history_search = query.strip()
        self.отобразитьИсториюОпераций()

    def _set_history_filter(self, flt: str) -> None:
        self._history_filter = flt
        self.отобразитьИсториюОпераций()

    def _set_history_period(self, period: str) -> None:
        self._history_period = period
        self.отобразитьИсториюОпераций()

    def _delete_tx(self, tx_id: int) -> None:
        if messagebox.askyesno("Удаление", "Удалить выбранную транзакцию?", parent=self.root):
            self.контроллер_транзакций.удалитьТранзакцию(tx_id)
            self.отобразитьИсториюОпераций()
