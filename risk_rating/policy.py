"""A-to-F rating policy and the credit action attached to each grade.

The rules read like a credit policy, not like a model: each grade has
explicit thresholds on how late the customer pays (severity) and how often
(recurrence). Anyone on the commercial team can check why a customer got a
grade. All thresholds are parameters, so the policy can be tuned to the
company's own risk appetite.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

GRADES = ["A", "B", "C", "D", "E", "F"]

ACTIONS = {
    "A": "Standard terms, eligible for higher limit",
    "B": "Standard terms",
    "C": "Keep limit, monitor monthly",
    "D": "Reduce limit, no new orders while overdue",
    "E": "Cash on delivery",
    "F": "Block new orders, send to collections",
}


@dataclass
class Policy:
    # severity: worst delay (paid late or still overdue) in the last 12 months, in days
    worst_b: int = 10
    worst_c: int = 30
    worst_d: int = 60
    open_e: int = 60        # still overdue more than this -> E
    open_f: int = 90        # still overdue more than this -> F (default)
    # recurrence: share of the last 12 months' invoices paid more than 15 days late
    late_b: float = 0.10
    late_c: float = 0.25
    late_d: float = 0.50
    # not enough history: best possible grade is C
    min_tenure_months: float = 6
    min_active_months: int = 3


def rate(f: pd.DataFrame, p: Policy = Policy()) -> pd.DataFrame:
    worst = f[["worst_delay_12m", "max_days_overdue"]].max(axis=1)
    late = f["late_share_12m"]
    conditions = [
        f["max_days_overdue"] > p.open_f,
        (f["max_days_overdue"] > p.open_e) | (worst > p.open_f),
        (worst > p.worst_d) | (late > p.late_d),
        (worst > p.worst_c) | (late > p.late_c),
        (worst > p.worst_b) | (late > p.late_b),
    ]
    grade = pd.Series(np.select(conditions, ["F", "E", "D", "C", "B"], default="A"), index=f.index)

    thin = (f["tenure_months"] < p.min_tenure_months) | (f["active_months_12m"] < p.min_active_months)
    capped = thin & grade.isin(["A", "B"])
    grade[capped] = "C"

    reason = np.select(
        conditions,
        [
            "Invoice more than 90 days overdue",
            "Invoice 61-90 days overdue, or paid more than 90 days late",
            "Paid more than 60 days late, or late on over half of invoices",
            "Paid more than 30 days late, or late on over a quarter of invoices",
            "Paid more than 10 days late, or late on over 10% of invoices",
        ],
        default="Paid on time in the last 12 months",
    )
    reason = np.where(capped, "Good payer, but short or irregular buying history", reason)
    out = f.copy()
    out["grade"] = pd.Categorical(grade, categories=GRADES, ordered=True)
    out["reason"] = reason
    out["action"] = out["grade"].astype(str).map(ACTIONS)
    return out
