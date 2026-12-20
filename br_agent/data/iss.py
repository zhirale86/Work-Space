"""Клиент MOEX ISS (iss.moex.com) для фьючерсов BR. Бесплатный доступ, без ключа.

Особенности, проверенные на живых ответах (декабрь 2026):
- Сертификат биржи выпущен НУЦ Минцифры (Russian Trusted Root CA). Его нет в стандартных
  хранилищах, путь к файлу с ним задаётся в MOEX_CA_BUNDLE.
- Свечи отдаются страницами по 500 штук, следующая страница — параметр start.
- Время — московское, без часового пояса.
- Коды контрактов повторяются раз в 10 лет: по BRZ9 ISS отдаёт BR-12.19. Год проверяется.
- Открытый интерес по группам (физлица/юрлица) бесплатно доступен только с задержкой 14 дней.
"""

from __future__ import annotations

import os
from datetime import date, datetime

import httpx
import pandas as pd

from .contracts import secid as make_secid
from .continuous import Contract

BASE_URL = "https://iss.moex.com/iss"
FORTS = "engines/futures/markets/forts"
PAGE = 500


class IssError(RuntimeError):
    pass


def _table(payload: dict, name: str) -> pd.DataFrame:
    if name not in payload:
        raise IssError(f"в ответе нет таблицы {name!r}: {list(payload)}")
    t = payload[name]
    if t["columns"] == ["ERROR_MESSAGE"]:
        raise IssError(t["data"][0][0] if t["data"] else "ошибка ISS без текста")
    return pd.DataFrame(t["data"], columns=t["columns"])


class IssClient:
    def __init__(self, ca_bundle: str | None = None, timeout: float = 30.0, transport: httpx.BaseTransport | None = None):
        verify: str | bool = ca_bundle or os.environ.get("MOEX_CA_BUNDLE") or True
        self._http = httpx.Client(base_url=BASE_URL, timeout=timeout, verify=verify, transport=transport)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "IssClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _get(self, path: str, **params) -> dict:
        params = {"iss.meta": "off", **{k: v for k, v in params.items() if v is not None}}
        resp = self._http.get(f"/{path}.json", params=params)
        resp.raise_for_status()
        return resp.json()

    # --- контракты ---------------------------------------------------------------------

    def active_contracts(self, asset: str = "BR") -> pd.DataFrame:
        """Торгующиеся контракты: SECID, срок, шаг цены, стоимость шага, ГО. По сроку."""
        cols = "SECID,SHORTNAME,ASSETCODE,LASTTRADEDATE,MINSTEP,STEPPRICE,INITIALMARGIN,PREVSETTLEPRICE"
        df = _table(self._get(f"{FORTS}/securities", **{"iss.only": "securities", "securities.columns": cols}), "securities")
        df = df[df["ASSETCODE"] == asset].copy()
        df["LASTTRADEDATE"] = pd.to_datetime(df["LASTTRADEDATE"]).dt.date
        return df.sort_values("LASTTRADEDATE").reset_index(drop=True)

    def contract(self, year: int, month: int) -> Contract | None:
        """Контракт BR на месяц. None, если такого нет (ISS вернул контракт другого десятилетия)."""
        code = make_secid(year, month)
        desc = _table(self._get(f"securities/{code}", **{"iss.only": "description"}), "description")
        values = dict(zip(desc["name"], desc["value"]))
        last = values.get("LSTTRADE")
        if not last:
            return None
        last_date = date.fromisoformat(last)
        # экспирация BR — в последних числах предыдущего или первых числах своего месяца
        if abs((last_date - date(year, month, 1)).days) > 20:
            return None
        return Contract(code, last_date)

    def contracts_between(self, start: date, end: date) -> list[Contract]:
        """Все контракты BR с экспирацией от `start` до `end` + 2 месяца (чтобы захватить следующий)."""
        out: list[Contract] = []
        y, m = start.year, start.month
        stop = (end.year, end.month + 2) if end.month <= 10 else (end.year + 1, end.month - 10)
        while (y, m) <= stop:
            c = self.contract(y, m)
            if c:
                out.append(c)
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        return out

    # --- свечи и дневная история -------------------------------------------------------

    def candles(self, code: str, interval: int, start: date | datetime, end: date | datetime | None = None) -> pd.DataFrame:
        """Свечи контракта. interval: 1, 10, 60 (минуты), 24 (день), 7 (неделя).

        Индекс — начало свечи (МСК). Колонки: open, high, low, close, volume.
        """
        frames: list[pd.DataFrame] = []
        offset = 0
        while True:
            payload = self._get(
                f"{FORTS}/securities/{code}/candles",
                interval=interval,
                start=offset,
                **{"from": str(start), "till": str(end) if end else None},
            )
            page = _table(payload, "candles")
            if page.empty:
                break
            frames.append(page)
            if len(page) < PAGE:
                break
            offset += len(page)
        if not frames:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"], index=pd.DatetimeIndex([], name="begin"))
        df = pd.concat(frames, ignore_index=True)
        df["begin"] = pd.to_datetime(df["begin"])
        df = df.drop_duplicates("begin").set_index("begin").sort_index()
        return df[["open", "high", "low", "close", "volume"]].astype(float)

    def daily_history(self, code: str, start: date) -> pd.DataFrame:
        """Дневные итоги: close, расчётная цена, объём, открытый интерес (контрактов)."""
        frames: list[pd.DataFrame] = []
        offset = 0
        while True:
            page = _table(self._get(f"history/{FORTS}/securities/{code}", start=offset, **{"from": str(start)}), "history")
            if page.empty:
                break
            frames.append(page)
            if len(page) < 100:
                break
            offset += len(page)
        if not frames:
            return pd.DataFrame()
        df = pd.concat(frames, ignore_index=True)
        df["TRADEDATE"] = pd.to_datetime(df["TRADEDATE"])
        df = df.set_index("TRADEDATE").sort_index()
        return df.rename(columns={"CLOSE": "close", "SETTLEPRICE": "settle", "VOLUME": "volume", "OPENPOSITION": "open_interest"})[
            ["close", "settle", "volume", "open_interest"]
        ]

    # --- рынок ---------------------------------------------------------------------------

    def usd_rub(self, start: date) -> pd.Series:
        """Индикативный курс USD/RUB Мосбиржи (клиринговые значения)."""
        df = _table(
            self._get("statistics/engines/futures/markets/indicativerates/securities/USD/RUB", **{"from": str(start)}),
            "securities",
        )
        idx = pd.to_datetime(df["tradedate"] + " " + df["tradetime"])
        return pd.Series(df["rate"].to_numpy(dtype=float), index=idx, name="usd_rub")

    def open_interest_groups(self, start: date, end: date) -> pd.DataFrame:
        """Открытый интерес BR по группам (FIZ/YUR), шаг 5 минут. Бесплатно — только старше 14 дней."""
        payload = self._get("analyticalproducts/futoi/securities/br", **{"from": str(start), "till": str(end)})
        df = _table(payload, list(payload)[0])
        df["ts"] = pd.to_datetime(df["tradedate"] + " " + df["tradetime"])
        return df[["ts", "clgroup", "pos", "pos_long", "pos_short", "pos_long_num", "pos_short_num"]]

