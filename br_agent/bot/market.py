"""Доступ к рыночным данным для бота: кэш поверх загрузчика этапа 1."""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Callable
from datetime import date

import pandas as pd

from ..analysis.snapshot import snapshot
from ..data.iss import IssClient
from ..data.loader import load_series
from .sizing import ContractSpec

# сколько секунд считать загруженный ряд свежим
TTL = {"M15": 60, "H1": 120, "H4": 300, "D1": 900, "W1": 3600}
SPEC_TTL = 3600


class Market:
    def __init__(
        self,
        series_fn: Callable[[str], pd.DataFrame] | None = None,
        specs_fn: Callable[[], pd.DataFrame] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._client: IssClient | None = None
        self._series_fn = series_fn or (lambda tf: load_series(self._iss(), tf, today=date.today()))
        self._specs_fn = specs_fn or (lambda: self._iss().active_contracts())
        self._clock = clock
        self._cache: dict[str, tuple[float, pd.DataFrame]] = {}
        self._specs: tuple[float, pd.DataFrame] | None = None
        self._lock = threading.Lock()

    def iss(self) -> IssClient:
        if self._client is None:
            self._client = IssClient()
        return self._client

    _iss = iss

    def series(self, tf: str) -> pd.DataFrame:
        with self._lock:  # один загрузчик за раз: ISS не любит параллельные пачки запросов
            hit = self._cache.get(tf)
            if hit and self._clock() - hit[0] < TTL.get(tf, 120):
                return hit[1]
            df = self._series_fn(tf)
            self._cache[tf] = (self._clock(), df)
            return df

    def spec(self, secid: str) -> ContractSpec | None:
        with self._lock:
            if not self._specs or self._clock() - self._specs[0] >= SPEC_TTL:
                self._specs = (self._clock(), self._specs_fn())
            df = self._specs[1]
        row = df[df["SECID"] == secid]
        if row.empty:
            return None
        r = row.iloc[0]
        return ContractSpec(secid, float(r["MINSTEP"]), float(r["STEPPRICE"]), float(r["INITIALMARGIN"]))

    def front_spec(self) -> ContractSpec | None:
        """Спецификация контракта, который сейчас в непрерывном ряду H1."""
        return self.spec(str(self.series("H1")["contract"].iloc[-1]))

    def analyze(self, tf: str) -> tuple[dict, ContractSpec | None]:
        snap = snapshot(self.series(tf), tf)
        return snap, self.spec(snap["contract"])

    # асинхронные обёртки: загрузка идёт в потоке, бот не зависает
    async def analyze_async(self, tf: str) -> tuple[dict, ContractSpec | None]:
        return await asyncio.to_thread(self.analyze, tf)

    async def front_spec_async(self) -> ContractSpec | None:
        return await asyncio.to_thread(self.front_spec)
