"""Контроллеры (<<control>>) базовой диаграммы классов (Рис. 5)."""

import csv
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import hashlib
from typing import Any, Dict, List, Optional, Tuple

from models.entities import (
    Категория,
    ЛимитБюджета,
    Отчет,
    Пользователь,
    Транзакция,
    Уведомление,
)
from storage.repository import ХранилищеДанных


KOPECK = Decimal("0.01")


def _to_money(value: Decimal) -> Decimal:
    """Нормализует денежную сумму до копеек (2 знака после запятой)."""
    return Decimal(str(value)).quantize(KOPECK, rounding=ROUND_HALF_UP)


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _period_bounds(период: str, today: Optional[date] = None) -> Tuple[date, date]:
    today = today or date.today()
    p = период.lower()
    if p == "неделя":
        start = today - timedelta(days=6)
        end = today
    elif p == "год":
        start = date(today.year, 1, 1)
        end = date(today.year, 12, 31)
    else:  # "месяц" по умолчанию
        start = date(today.year, today.month, 1)
        if today.month == 12:
            end = date(today.year, 12, 31)
        else:
            end = date(today.year, today.month + 1, 1) - timedelta(days=1)
    return start, end


class КонтроллерПользователей:
    """Управление регистрацией, авторизацией и профилями пользователей."""

    def __init__(self, хранилище: ХранилищеДанных) -> None:
        self.хранилище = хранилище
        self.текущий_пользователь: Optional[Пользователь] = None

    def зарегистрировать(self, email: str, пароль: str, имя: str = "Пользователь") -> Пользователь:
        # Расширение: параметр `имя` добавлен как необязательный (на Рис. 5 только email, пароль)
        email = email.strip().lower()
        if not email or "@" not in email:
            raise ValueError("Введите корректный email")
        if len(пароль) < 4:
            raise ValueError("Пароль должен содержать минимум 4 символа")
        for user in self.хранилище.загрузить_все(Пользователь):
            if user.email.lower() == email:
                raise ValueError("Пользователь с таким email уже существует")
        пользователь = Пользователь(
            id=0,
            имя=имя.strip() or email.split("@")[0],
            email=email,
            пароль=_hash_password(пароль),
        )
        self.хранилище.сохранить(пользователь)
        self.текущий_пользователь = пользователь
        return пользователь

    def авторизовать(self, email: str, пароль: str) -> Optional[Пользователь]:
        email = email.strip().lower()
        hashed = _hash_password(пароль)
        for user in self.хранилище.загрузить_все(Пользователь):
            if user.email.lower() == email and user.пароль == hashed:
                self.текущий_пользователь = user
                return user
        return None

    # Расширения для настройки профиля (Рис. 3: «Зарегистрироваться и настроить профиль»)
    def получитьВсехПользователей(self) -> List[Пользователь]:
        return self.хранилище.загрузить_все(Пользователь)

    def обновитьПрофиль(self, пользователь_id: int, новое_имя: str) -> Optional[Пользователь]:
        user = self.хранилище.загрузить(пользователь_id, Пользователь)
        if not user:
            return None
        новое_имя = новое_имя.strip()
        if not новое_имя:
            raise ValueError("Имя пользователя не может быть пустым")
        user.имя = новое_имя
        self.хранилище.сохранить(user)
        if self.текущий_пользователь and self.текущий_пользователь.id == user.id:
            self.текущий_пользователь = user
        return user


class КонтроллерБюджета:
    """Подсистема планирования и контроля бюджета."""

    def __init__(self, хранилище: ХранилищеДанных) -> None:
        self.хранилище = хранилище

    def установитьЛимит(
        self,
        сумма: Decimal,
        период: str = "месяц",
        категория: str = "Общий",
        пользователь_id: Optional[int] = None,
    ) -> ЛимитБюджета:
        # Расширение: добавлены необязательные `категория` и `пользователь_id`
        сумма_dec = _to_money(сумма)
        if сумма_dec < KOPECK:
            raise ValueError("Сумма лимита должна быть не меньше 0.01 BYN")
        start, end = _period_bounds(период)
        for lim in self.хранилище.загрузить_все(ЛимитБюджета):
            if (
                lim.категория == категория
                and lim.период == период
                and lim.пользователь_id == пользователь_id
            ):
                lim.сумма = сумма_dec
                lim.датаНачала = start
                lim.датаОкончания = end
                return self.хранилище.сохранить(lim)

        лимит = ЛимитБюджета(
            id=0,
            сумма=сумма_dec,
            период=период,
            датаНачала=start,
            датаОкончания=end,
            категория=категория,
            пользователь_id=пользователь_id,
        )
        return self.хранилище.сохранить(лимит)

    def проверитьЛимит(
        self,
        категория: str,
        сумма: Decimal,
        пользователь_id: Optional[int] = None,
    ) -> Tuple[bool, Optional[Уведомление]]:
        """Проверяет превышение лимита по категории и общего лимита.

        Возвращает (превышен_ли_лимит, объект_уведомления_или_None).
        """
        лимиты = [
            lim
            for lim in self.хранилище.загрузить_все(ЛимитБюджета)
            if пользователь_id is None or lim.пользователь_id in (None, пользователь_id)
        ]
        транзакции = [
            tx
            for tx in self.хранилище.загрузить_все(Транзакция)
            if tx.тип == "расход"
            and (пользователь_id is None or tx.пользователь_id in (None, пользователь_id))
        ]

        for target_cat in (категория, "Общий"):
            matched = [l for l in лимиты if l.категория == target_cat]
            if not matched:
                continue
            lim = matched[-1]
            spent = sum(
                (
                    tx.сумма
                    for tx in транзакции
                    if lim.датаНачала <= tx.дата <= lim.датаОкончания
                    and (target_cat == "Общий" or tx.категория == target_cat)
                ),
                Decimal("0.00"),
            )
            if spent > lim.сумма:
                текст = (
                    f"Превышен лимит по категории «{target_cat}» ({lim.период}): "
                    f"потрачено {spent:.2f} BYN из {lim.сумма:.2f} BYN"
                )
                уведомление = Уведомление(
                    id=0,
                    текст=текст,
                    дата=date.today(),
                    тип="превышение",
                    прочитано=False,
                    пользователь_id=пользователь_id,
                )
                self.хранилище.сохранить(уведомление)
                return True, уведомление

        return False, None

    def получитьЛимиты(self, пользователь_id: Optional[int] = None) -> List[ЛимитБюджета]:
        return [
            lim
            for lim in self.хранилище.загрузить_все(ЛимитБюджета)
            if пользователь_id is None or lim.пользователь_id in (None, пользователь_id)
        ]

    def получитьУведомления(self, пользователь_id: Optional[int] = None) -> List[Уведомление]:
        items = [
            n
            for n in self.хранилище.загрузить_все(Уведомление)
            if пользователь_id is None or n.пользователь_id in (None, пользователь_id)
        ]
        return sorted(items, key=lambda n: (n.дата, n.id), reverse=True)

    def отметитьУведомлениеПрочитанным(self, notification_id: int) -> Optional[Уведомление]:
        notif = self.хранилище.загрузить(notification_id, Уведомление)
        if notif:
            notif.прочитано = True
            return self.хранилище.сохранить(notif)
        return None


class КонтроллерТранзакций:
    """Подсистема учёта транзакций и категорий."""

    def __init__(
        self,
        хранилище: ХранилищеДанных,
        контроллер_бюджета: КонтроллерБюджета,
    ) -> None:
        self.хранилище = хранилище
        self.контроллер_бюджета = контроллер_бюджета

    def добавитьТранзакцию(
        self,
        сумма: Decimal,
        категория: str,
        комментарий: str = "",
        тип: str = "расход",
        дата_операции: Optional[date] = None,
        пользователь_id: Optional[int] = None,
    ) -> Tuple[Транзакция, Optional[Уведомление]]:
        сумма_dec = _to_money(сумма)
        if сумма_dec < KOPECK:
            raise ValueError("Минимальная сумма транзакции — 0.01 BYN")

        tx = Транзакция(
            id=0,
            сумма=сумма_dec,
            дата=дата_операции or date.today(),
            тип=тип,
            комментарий=комментарий,
            категория=категория,
            пользователь_id=пользователь_id,
        )
        self.хранилище.сохранить(tx)

        уведомление = None
        if тип == "расход":
            превышен, уведомление = self.контроллер_бюджета.проверитьЛимит(
                категория, tx.сумма, пользователь_id=пользователь_id
            )
            if not превышен:
                уведомление = None
        return tx, уведомление

    def удалитьТранзакцию(self, id: int) -> bool:
        return self.хранилище.удалить(id, Транзакция)

    def получитьТранзакции(
        self,
        период: str = "месяц",
        пользователь_id: Optional[int] = None,
    ) -> List[Транзакция]:
        all_tx = [
            tx
            for tx in self.хранилище.загрузить_все(Транзакция)
            if пользователь_id is None or tx.пользователь_id in (None, пользователь_id)
        ]
        if период == "все":
            return sorted(all_tx, key=lambda t: (t.дата, t.id), reverse=True)
        start, end = _period_bounds(период)
        filtered = [tx for tx in all_tx if start <= tx.дата <= end]
        return sorted(filtered, key=lambda t: (t.дата, t.id), reverse=True)

    # Расширения: справочник категорий
    def получитьКатегории(
        self, тип: Optional[str] = None, пользователь_id: Optional[int] = None
    ) -> List[Категория]:
        cats = [
            c
            for c in self.хранилище.загрузить_все(Категория)
            if пользователь_id is None or c.пользователь_id in (None, пользователь_id)
        ]
        if тип:
            return [c for c in cats if c.тип == тип]
        return cats

    def добавитьКатегорию(
        self, название: str, тип: str = "расход", пользователь_id: Optional[int] = None
    ) -> Категория:
        название = название.strip()
        if not название:
            raise ValueError("Название категории не может быть пустым")
        for existing in self.получитьКатегории(тип=тип, пользователь_id=пользователь_id):
            if existing.название.lower() == название.lower():
                return existing
        cat = Категория(id=0, название=название, тип=тип, пользователь_id=пользователь_id)
        return self.хранилище.сохранить(cat)

    def удалитьКатегорию(self, category_id: int) -> bool:
        return self.хранилище.удалить(category_id, Категория)


class КонтроллерАналитики:
    """Подсистема аналитики и отчётности."""

    def __init__(
        self,
        хранилище: ХранилищеДанных,
        контроллер_транзакций: Optional[КонтроллерТранзакций] = None,
    ) -> None:
        self.хранилище = хранилище
        self.контроллер_транзакций = контроллер_транзакций

    def _compute_report_data(
        self,
        период: str,
        тип: str,
        пользователь_id: Optional[int] = None,
    ) -> Tuple[date, date, Decimal, Dict[str, Decimal]]:
        start, end = _period_bounds(период)
        txs = [
            tx
            for tx in self.хранилище.загрузить_все(Транзакция)
            if start <= tx.дата <= end
            and tx.тип == тип
            and (пользователь_id is None or tx.пользователь_id in (None, пользователь_id))
        ]
        by_cat: Dict[str, Decimal] = {}
        total = Decimal("0.00")
        for tx in txs:
            by_cat[tx.категория] = by_cat.get(tx.категория, Decimal("0.00")) + tx.сумма
            total += tx.сумма
        return start, end, total, by_cat

    def сформироватьОтчет(
        self,
        период: str = "месяц",
        тип: str = "расход",
        пользователь_id: Optional[int] = None,
        сохранить_в_бд: bool = True,
    ) -> Отчет:
        """Создаёт аналитический отчёт и при `сохранить_в_бд=True` сохраняет его в ХранилищеДанных."""
        start, end, total, by_cat = self._compute_report_data(период, тип, пользователь_id)
        отчет = Отчет(
            id=0,
            сумма=total,
            период=период,
            датаНачала=start,
            датаОкончания=end,
            тип=тип,
            пользователь_id=пользователь_id,
            данные_по_категориям=by_cat,
        )
        if сохранить_в_бд:
            self.хранилище.сохранить(отчет)
        return отчет

    def получитьСтатистику(
        self,
        период: str = "месяц",
        пользователь_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        start, end = _period_bounds(период)
        txs = [
            tx
            for tx in self.хранилище.загрузить_все(Транзакция)
            if start <= tx.дата <= end
            and (пользователь_id is None or tx.пользователь_id in (None, пользователь_id))
        ]
        доходы = sum((t.сумма for t in txs if t.тип == "доход"), Decimal("0.00"))
        расходы = sum((t.сумма for t in txs if t.тип == "расход"), Decimal("0.00"))
        по_категориям: Dict[str, Decimal] = {}
        for t in txs:
            if t.тип == "расход":
                по_категориям[t.категория] = (
                    по_категориям.get(t.категория, Decimal("0.00")) + t.сумма
                )
        return {
            "период": период,
            "доходы": доходы,
            "расходы": расходы,
            "баланс": доходы - расходы,
            "по_категориям": по_категориям,
        }

    # Расширения: просмотр истории сформированных отчётов и экспорт в файл
    def получитьОтчеты(self, пользователь_id: Optional[int] = None) -> List[Отчет]:
        reports = [
            r
            for r in self.хранилище.загрузить_все(Отчет)
            if пользователь_id is None or r.пользователь_id in (None, пользователь_id)
        ]
        return sorted(reports, key=lambda r: r.id, reverse=True)

    def экспортироватьОтчет(self, отчет: Отчет, filepath: str) -> str:
        """Сохраняет отчёт в CSV или TXT файл."""
        _, _, total, by_cat = self._compute_report_data(
            отчет.период, отчет.тип, отчет.пользователь_id
        )
        if not отчет.данные_по_категориям:
            отчет.данные_по_категориям = by_cat
            if отчет.сумма == Decimal("0.00"):
                отчет.сумма = total

        if filepath.lower().endswith(".csv"):
            with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(["Отчёт ID", отчет.id])
                writer.writerow(["Период", f"{отчет.период} ({отчет.датаНачала} — {отчет.датаОкончания})"])
                writer.writerow(["Тип", отчет.тип])
                writer.writerow(["Итого (BYN)", f"{отчет.сумма:.2f}"])
                writer.writerow([])
                writer.writerow(["Категория", "Сумма (BYN)", "Доля (%)"])
                for cat, val in sorted(отчет.данные_по_категориям.items(), key=lambda kv: kv[1], reverse=True):
                    pct = (val / отчет.сумма * 100) if отчет.сумма > 0 else Decimal("0")
                    writer.writerow([cat, f"{val:.2f}", f"{pct:.1f}%"])
        else:
            lines = [
                f"АНАЛИТИЧЕСКИЙ ОТЧЁТ №{отчет.id}",
                f"Период: {отчет.период} ({отчет.датаНачала.strftime('%d.%m.%Y')} — {отчет.датаОкончания.strftime('%d.%m.%Y')})",
                f"Тип операций: {отчет.тип}",
                f"Итого: {отчет.сумма:.2f} BYN",
                "-" * 42,
                "Разбивка по категориям:",
            ]
            for cat, val in sorted(отчет.данные_по_категориям.items(), key=lambda kv: kv[1], reverse=True):
                pct = (val / отчет.сумма * 100) if отчет.сумма > 0 else Decimal("0")
                lines.append(f"  - {cat}: {val:.2f} BYN ({pct:.1f}%)")
            with open(filepath, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        return filepath
