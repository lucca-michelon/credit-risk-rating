"""CLI: python -m risk_rating [--invoices file.csv] [--as-of 2025-12-31] [--out output]"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from .backtest import backtest, gini
from .data import load_invoices, synthetic_invoices
from .features import features
from .policy import rate
from .report import write


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="A-to-F credit rating of a B2B customer base from payment history.")
    p.add_argument("--invoices", help="CSV with customer_id, invoice_id, issue_date, due_date, paid_date, amount "
                                      "(default: synthetic data)")
    p.add_argument("--as-of", help="rating date (default: last date in the data)")
    p.add_argument("--horizon", type=int, default=6, help="backtest horizon in months (default 6)")
    p.add_argument("--out", default="output")
    a = p.parse_args(argv)

    inv = load_invoices(a.invoices) if a.invoices else synthetic_invoices()
    last = max(inv["issue_date"].max(), inv["paid_date"].max())
    as_of = pd.Timestamp(a.as_of) if a.as_of else last.normalize()

    rated = rate(features(inv, as_of))
    rated = rated[rated["active_months_12m"] > 0]
    by_grade, migration, period = backtest(inv, as_of - pd.DateOffset(months=a.horizon), a.horizon)
    path = write(Path(a.out), rated, by_grade, migration, period, gini(by_grade))
    print(f"Rated {len(rated):,} active customers as of {as_of:%Y-%m-%d}.\nSummary: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
