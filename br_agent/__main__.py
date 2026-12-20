"""Сводка по BR из MOEX ISS: python -m br_agent H1  (таймфреймы: M15, H1, H4, D1, W1 и др.)"""

import json
import sys

from .analysis.snapshot import snapshot
from .data.iss import IssClient
from .data.loader import load_series


def main() -> int:
    tf = (sys.argv[1] if len(sys.argv) > 1 else "H1").upper()
    with IssClient() as client:
        series = load_series(client, tf)
        spec = client.active_contracts().set_index("SECID")
    snap = snapshot(series, tf)
    if snap["contract"] in spec.index:
        row = spec.loc[snap["contract"]]
        snap["contract_spec"] = {
            "last_trade_date": str(row["LASTTRADEDATE"]),
            "min_step": float(row["MINSTEP"]),
            "step_price_rub": float(row["STEPPRICE"]),
            "initial_margin_rub": float(row["INITIALMARGIN"]),
        }
    print(json.dumps(snap, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
