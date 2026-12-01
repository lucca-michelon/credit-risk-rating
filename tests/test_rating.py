import pandas as pd
import pytest

from risk_rating.backtest import backtest, defaults_between, gini
from risk_rating.data import synthetic_invoices
from risk_rating.features import features
from risk_rating.policy import GRADES, Policy, rate


def inv(rows):
    df = pd.DataFrame(rows, columns=["customer_id", "issue_date", "due_date", "paid_date", "amount"])
    for c in ["issue_date", "due_date", "paid_date"]:
        df[c] = pd.to_datetime(df[c])
    df["invoice_id"] = range(len(df))
    return df


def monthly(customer, start, n, delay_days=None, unpaid_last=False):
    """n monthly invoices due 30 days after issue, paid `delay_days` after due."""
    rows = []
    for i in range(n):
        issue = pd.Timestamp(start) + pd.DateOffset(months=i)
        due = issue + pd.Timedelta(days=30)
        paid = None if (unpaid_last and i == n - 1) else due + pd.Timedelta(days=delay_days or 0)
        rows.append([customer, issue, due, paid, 1000.0])
    return rows


AS_OF = "2025-12-31"


@pytest.fixture(scope="module")
def handmade():
    rows = (
        monthly("punctual", "2024-01-01", 22)
        + monthly("slightly_late", "2024-01-01", 22, delay_days=12)
        + monthly("late_45", "2024-01-01", 22, delay_days=45)
        + monthly("newcomer", "2025-10-01", 2)
        + monthly("stopped_paying", "2024-01-01", 19, unpaid_last=True)
    )
    return rate(features(inv(rows), AS_OF)).set_index("customer_id")


def test_grades_follow_the_policy(handmade):
    assert handmade.loc["punctual", "grade"] == "A"
    assert handmade.loc["slightly_late", "grade"] == "B"
    assert handmade.loc["late_45", "grade"] == "D"         # late on over half of invoices
    assert handmade.loc["newcomer", "grade"] == "C"        # clean but too little history
    assert handmade.loc["stopped_paying", "grade"] == "F"  # last invoice >90 days overdue


def test_every_grade_has_reason_and_action(handmade):
    assert handmade["reason"].notna().all()
    assert handmade["action"].notna().all()


def test_no_lookahead():
    rows = monthly("x", "2025-01-01", 6, delay_days=100)   # all paid >90 days late
    f = features(inv(rows), "2025-03-01")
    # on 2025-03-01 the first invoice (due 2025-01-31) is open and 29 days overdue, nothing paid yet
    assert f.loc[0, "worst_delay_12m"] == 29               # the future 100-day delay is not visible
    assert rate(f).loc[0, "grade"] not in {"E", "F"}


def test_thresholds_are_parameters(handmade):
    strict = rate(features(inv(monthly("y", "2024-01-01", 22, delay_days=12)), AS_OF), Policy(worst_b=15))
    assert strict.loc[0, "grade"] == "A"


def test_defaults_between():
    rows = monthly("d", "2025-01-01", 3, unpaid_last=True)
    d = defaults_between(inv(rows), pd.Timestamp("2025-03-01"), pd.Timestamp("2025-09-01"))
    assert "d" in d.index


@pytest.fixture(scope="module")
def synthetic():
    return synthetic_invoices(n_customers=600, seed=3)


def test_backtest_is_monotonic(synthetic):
    by_grade, migration, _ = backtest(synthetic, "2025-06-30")
    rates = by_grade["default_rate"].dropna()
    assert rates.is_monotonic_increasing
    assert gini(by_grade) > 0.5
    assert migration.shape == (len(GRADES), len(GRADES))
    assert (migration.sum(axis=1).round(6).isin([0, 1])).all()
