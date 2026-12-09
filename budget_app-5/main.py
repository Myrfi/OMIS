"""Точка входа в приложение (класс <<main>> Приложение, Рис. 5)."""

from decimal import Decimal
import sys

from check import run_check
from extensions.banking import АдаптерСбербанка, АдаптерТинькофф
from extensions.family import ГлаваСемьи, ОбщаяЦель
from injector import ИнжекторЗависимостей


class Приложение:
    """Класс <<main>> Приложение из базовой диаграммы классов (Рис. 5)."""

    def __init__(self, db_path: str = "budget.db") -> None:
        self.инжектор = ИнжекторЗависимостей(db_path=db_path)
        self.система = None

    def запустить(self, режим: str = "gui") -> None:
        if режим == "check":
            run_check()
            return

        if режим == "demo":
            self.инжектор = ИнжекторЗависимостей(db_path=":memory:")
            self.система = self.инжектор.инициализироватьСистему(seed_demo=True)
            self._run_console_demo()
        else:
            self.система = self.инжектор.инициализироватьСистему(seed_demo=True)
            self.система["интерфейс"].запустить_ui()

    def _run_console_demo(self) -> None:
        ctrl_u = self.система["контроллер_пользователей"]
        ctrl_tx = self.система["контроллер_транзакций"]
        ctrl_an = self.система["контроллер_аналитики"]

        user = ctrl_u.авторизовать("example@mail.ru", "123456")
        print(f"1. Авторизация: {user.имя} ({user.email})")

        tx_kop, _ = ctrl_tx.добавитьТранзакцию(
            Decimal("0.01"), "Продукты", "Пакет (1 копейка)", пользователь_id=user.id
        )
        tx_10kop, _ = ctrl_tx.добавитьТранзакцию(
            Decimal("0.10"), "Продукты", "Спички (10 копеек)", пользователь_id=user.id
        )
        print(f"2. Копейки: -{tx_kop.сумма:.2f} BYN и -{tx_10kop.сумма:.2f} BYN")

        tx, notif = ctrl_tx.добавитьТранзакцию(
            Decimal("80.00"), "Транспорт", "Поездка на такси", пользователь_id=user.id
        )
        print(f"3. Добавлена транзакция #{tx.id}: -{tx.сумма:.2f} BYN ({tx.категория})")
        if notif:
            print(f"   [УВЕДОМЛЕНИЕ]: {notif.текст}")

        report = ctrl_an.сформироватьОтчет("месяц", "расход", пользователь_id=user.id)
        print(f"4. Отчёт за {report.период} ({report.тип}): всего {report.сумма:.2f} BYN")
        for cat, val in report.данные_по_категориям.items():
            print(f"   - {cat}: {val:.2f} BYN")

        imported = self.система["импортер"].импортироватьВыписку(
            АдаптерСбербанка(), "месяц", пользователь_id=user.id
        )
        imported += self.система["импортер"].импортироватьВыписку(
            АдаптерТинькофф(), "месяц", пользователь_id=user.id
        )
        print(f"5. Направление 1 (Банковский API): импортировано {len(imported)} транзакций")

        stats = ctrl_an.получитьСтатистику("месяц", пользователь_id=user.id)
        self.система["прогнозатор"].проанализировать(stats)
        forecast = self.система["прогнозатор"].прогнозироватьРасходы("месяц")
        recs = self.система["прогнозатор"].получитьРекомендации()
        print(f"6. Направление 2 (ИИ-советник): прогноз расходов {forecast:.2f} BYN | {recs[0].текст}")

        fb = self.система["семейный_бюджет"]
        fb.добавить_члена_семьи(user, ГлаваСемьи())
        fb.установить_общую_цель(ОбщаяЦель(1, "Покупка авто", Decimal("25000.00")))
        print(f"7. Направление 3 (Семейный бюджет): участников={len(fb.участники)}, целей={len(fb.цели)}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "gui"
    app = Приложение()
    app.запустить(режим=mode)
