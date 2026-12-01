"""Invoice history: load a real one or generate a synthetic B2B book.

One row per invoice: customer_id, invoice_id, issue_date, due_date,
paid_date (empty if still open) and amount.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

REQUIRED = ["customer_id", "invoice_id", "issue_date", "due_date", "paid_date", "amount"]

# Payment behavior profiles: share of the base, chance an invoice is paid late,
# typical delay when late (days), monthly order rate.
PROFILES = {
    "punctual":     (0.45, 0.03, 4, 2.5),
    "occasional":   (0.25, 0.20, 12, 2.0),
    "slow":         (0.15, 0.55, 28, 1.5),
    "deteriorating": (0.08, 0.10, 10, 2.0),   # gets worse in the last year
    "defaulter":    (0.07, 0.40, 35, 1.5),    # stops paying at some point
}


def load_invoices(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Invoice file is missing columns: {missing}")
    for c in ["issue_date", "due_date", "paid_date"]:
        df[c] = pd.to_datetime(df[c], errors="coerce")
    return df


def synthetic_invoices(n_customers: int = 2500, start: str = "2021-01-01", end: str = "2025-12-31",
                       terms_days: int = 30, seed: int = 11) -> pd.DataFrame:
    """Five years of orders from small retailers buying on 30-day terms."""
    rng = np.random.default_rng(seed)
    start_ts, end_ts = pd.Timestamp(start), pd.Timestamp(end)
    days = (end_ts - start_ts).days
    names = list(PROFILES)
    weights = np.array([PROFILES[p][0] for p in names])
    rows, inv = [], 0
    for c in range(n_customers):
        profile = rng.choice(names, p=weights / weights.sum())
        _, p_late, delay, rate = PROFILES[profile]
        first = start_ts + pd.Timedelta(days=int(rng.integers(0, days - 60)))
        ticket = rng.lognormal(np.log(1_800), 0.6)
        stop = None
        if profile == "defaulter":
            stop = first + pd.Timedelta(days=int(rng.integers(120, max(121, (end_ts - first).days))))
        n_orders = rng.poisson(rate * (end_ts - first).days / 30)
        issue_days = np.sort(rng.integers(0, (end_ts - first).days, size=max(n_orders, 1)))
        for d in issue_days:
            issue = first + pd.Timedelta(days=int(d))
            if stop is not None and issue > stop + pd.Timedelta(days=int(rng.integers(30, 120))):
                break                                             # stops buying after it stops paying
            due = issue + pd.Timedelta(days=terms_days)
            pl, dl = p_late, delay
            if profile == "deteriorating" and issue > end_ts - pd.Timedelta(days=365):
                pl, dl = 0.6, 45
            if stop is not None and issue >= stop:
                paid = pd.NaT                                     # never paid
            elif rng.random() < pl:
                paid = due + pd.Timedelta(days=int(rng.gamma(2.0, dl / 2.0)) + 1)
            else:
                paid = due - pd.Timedelta(days=int(rng.integers(0, 6)))
            if pd.notna(paid) and paid > end_ts:
                paid = pd.NaT                                     # not paid yet at the end of data
            inv += 1
            rows.append({
                "customer_id": f"C{c + 1:05d}",
                "invoice_id": f"INV{inv:07d}",
                "issue_date": issue.normalize(),
                "due_date": due.normalize(),
                "paid_date": paid.normalize() if pd.notna(paid) else pd.NaT,
                "amount": round(float(ticket * rng.lognormal(0, 0.35)), 2),
                "_profile": profile,
            })
    return pd.DataFrame(rows)
