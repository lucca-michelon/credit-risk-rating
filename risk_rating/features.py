"""Payment-behavior features for every customer, as of any date.

Only information available on `as_of` is used: invoices issued up to that
date, and payments made up to that date. Running it for past dates gives the
history needed for backtests and migration matrices.
"""

from __future__ import annotations

import pandas as pd


def features(invoices: pd.DataFrame, as_of: str | pd.Timestamp, window_months: int = 12) -> pd.DataFrame:
    t = pd.Timestamp(as_of)
    start = t - pd.DateOffset(months=window_months)
    inv = invoices[invoices["issue_date"] <= t].copy()

    paid = inv["paid_date"].notna() & (inv["paid_date"] <= t)
    inv["open"] = ~paid
    inv["days_late"] = (inv["paid_date"] - inv["due_date"]).dt.days.clip(lower=0).where(paid)
    inv["days_overdue"] = (t - inv["due_date"]).dt.days.clip(lower=0).where(inv["open"])

    # Invoices that came due inside the window: did they get paid on time?
    due_win = inv[(inv["due_date"] > start) & (inv["due_date"] <= t)].copy()
    due_win["delay"] = due_win["days_late"].fillna(due_win["days_overdue"])
    due_win["late"] = due_win["delay"] > 15

    g_all = inv.groupby("customer_id")
    f = pd.DataFrame({
        "first_order": g_all["issue_date"].min(),
        "last_order": g_all["issue_date"].max(),
        "open_amount": inv[inv["open"]].groupby("customer_id")["amount"].sum(),
        "overdue_amount": inv[inv["open"] & (inv["days_overdue"] > 0)].groupby("customer_id")["amount"].sum(),
        "max_days_overdue": inv[inv["open"]].groupby("customer_id")["days_overdue"].max(),
    })
    g_win = due_win.groupby("customer_id")
    f["invoices_12m"] = g_win.size()
    f["late_share_12m"] = g_win["late"].mean()
    f["worst_delay_12m"] = g_win["delay"].max()
    f["avg_delay_12m"] = g_win.apply(
        lambda x: (x["delay"] * x["amount"]).sum() / x["amount"].sum(), include_groups=False)
    orders_win = inv[inv["issue_date"] > start]
    f["active_months_12m"] = orders_win.groupby("customer_id")["issue_date"].apply(lambda s: s.dt.to_period("M").nunique())
    f["volume_12m"] = orders_win.groupby("customer_id")["amount"].sum()

    f["tenure_months"] = ((t - f["first_order"]).dt.days / 30.4).round(1)
    f["months_since_last_order"] = ((t - f["last_order"]).dt.days / 30.4).round(1)
    fill0 = ["open_amount", "overdue_amount", "max_days_overdue", "invoices_12m", "late_share_12m",
             "worst_delay_12m", "avg_delay_12m", "active_months_12m", "volume_12m"]
    f[fill0] = f[fill0].fillna(0)
    f.insert(0, "as_of", t.normalize())
    return f.reset_index().rename(columns={"index": "customer_id"})
