"""Does the grade predict who defaults? Rate customers at a past date and
check what happened over the following months.

Default: an invoice more than 90 days overdue at the end of the horizon, or an
invoice paid more than 90 days late during it.
"""

from __future__ import annotations

import pandas as pd

from .features import features
from .policy import GRADES, Policy, rate


def defaults_between(invoices: pd.DataFrame, t0: pd.Timestamp, t1: pd.Timestamp) -> pd.Series:
    inv = invoices[invoices["issue_date"] <= t1]
    unpaid_90 = inv["paid_date"].isna() | (inv["paid_date"] > t1)
    unpaid_90 &= (t1 - inv["due_date"]).dt.days > 90
    paid_late_90 = inv["paid_date"].between(t0, t1, inclusive="right") & \
        ((inv["paid_date"] - inv["due_date"]).dt.days > 90)
    hit = inv.loc[unpaid_90 | paid_late_90, "customer_id"].unique()
    return pd.Series(True, index=hit, name="defaulted")


def backtest(invoices: pd.DataFrame, as_of: str, horizon_months: int = 6, p: Policy = Policy()):
    t0 = pd.Timestamp(as_of)
    t1 = t0 + pd.DateOffset(months=horizon_months)
    r0 = rate(features(invoices, t0), p)
    r0 = r0[r0["active_months_12m"] > 0]                     # active customers only
    d = defaults_between(invoices, t0, t1)
    r0["defaulted"] = r0["customer_id"].map(d).fillna(False).astype(bool)

    by_grade = r0.groupby("grade", observed=False).agg(
        customers=("customer_id", "count"),
        exposure=("open_amount", "sum"),
        defaults=("defaulted", "sum"),
    )
    by_grade["default_rate"] = by_grade["defaults"] / by_grade["customers"].where(by_grade["customers"] > 0)

    r1 = rate(features(invoices, t1), p).set_index("customer_id")["grade"]
    mig = r0.assign(grade_after=r0["customer_id"].map(r1)).dropna(subset=["grade_after"])
    migration = pd.crosstab(mig["grade"], mig["grade_after"], normalize="index").reindex(
        index=GRADES, columns=GRADES).fillna(0)
    return by_grade, migration, (t0, t1)


def gini(by_grade: pd.DataFrame, exclude=("F",)) -> float:
    """Accuracy ratio of the grade as a ranking of default risk (0 = random, 1 = perfect).

    F is excluded by default: an F customer has already defaulted, so counting
    it would inflate the result.
    """
    g = by_grade.loc[[x for x in GRADES[::-1] if x not in exclude]]   # worst grades first
    good = g["customers"] - g["defaults"]
    cum_bad = (g["defaults"].cumsum() / g["defaults"].sum()).values
    cum_good = (good.cumsum() / good.sum()).values
    prev_bad, prev_good, area = 0.0, 0.0, 0.0
    for b, gd in zip(cum_bad, cum_good):
        area += (gd - prev_good) * (b + prev_bad) / 2
        prev_bad, prev_good = b, gd
    return 2 * area - 1
