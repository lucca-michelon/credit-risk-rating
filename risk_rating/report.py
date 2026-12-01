"""Charts and Markdown summary of the rated portfolio and the backtest."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["svg.fonttype"] = "none"
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mtick  # noqa: E402
import pandas as pd  # noqa: E402

from .policy import ACTIONS, GRADES  # noqa: E402

COLORS = dict(zip(GRADES, ["#15803d", "#65a30d", "#ca8a04", "#ea580c", "#dc2626", "#7f1d1d"]))


def money(x: float) -> str:
    return f"${x/1e6:,.1f}M" if abs(x) >= 1e6 else f"${x/1e3:,.0f}k"


def _style(ax, title):
    ax.set_title(title, loc="left", fontsize=11, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)


def charts(dist: pd.DataFrame, by_grade: pd.DataFrame, migration: pd.DataFrame, out: Path):
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.2))
    axes[0].bar(dist.index.astype(str), dist["share_customers"] * 100, color=[COLORS[g] for g in dist.index])
    _style(axes[0], "Customers by grade")
    axes[1].bar(dist.index.astype(str), dist["exposure"] / 1e6, color=[COLORS[g] for g in dist.index])
    _style(axes[1], "Open exposure by grade ($M)")
    axes[0].yaxis.set_major_formatter(mtick.PercentFormatter())
    fig.tight_layout()
    fig.savefig(out / "distribution.svg")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.bar(by_grade.index.astype(str), by_grade["default_rate"] * 100, color=[COLORS[g] for g in by_grade.index])
    for i, v in enumerate(by_grade["default_rate"].fillna(0) * 100):
        ax.text(i, v + 1.5, f"{v:.1f}%", ha="center", fontsize=8)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_ylim(0, 110)
    _style(ax, "Default rate in the next 6 months, by grade at the start")
    fig.tight_layout()
    fig.savefig(out / "backtest.svg")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.2, 4.2))
    ax.imshow(migration.values, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(GRADES)), GRADES)
    ax.set_yticks(range(len(GRADES)), GRADES)
    ax.set_xlabel("Grade 6 months later")
    ax.set_ylabel("Grade at the start")
    for i in range(len(GRADES)):
        for j in range(len(GRADES)):
            v = migration.values[i, j]
            if v >= 0.005:
                ax.text(j, i, f"{v:.0%}", ha="center", va="center", fontsize=8,
                        color="white" if v > 0.5 else "black")
    ax.set_title("Rating migration", loc="left", fontsize=11, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out / "migration.svg")
    plt.close(fig)


def distribution(rated: pd.DataFrame) -> pd.DataFrame:
    d = rated.groupby("grade", observed=False).agg(customers=("customer_id", "count"),
                                                    exposure=("open_amount", "sum"),
                                                    volume_12m=("volume_12m", "sum"))
    d["share_customers"] = d["customers"] / d["customers"].sum()
    d["share_exposure"] = d["exposure"] / d["exposure"].sum()
    return d


def write(out: Path, rated: pd.DataFrame, by_grade: pd.DataFrame, migration: pd.DataFrame,
          period: tuple, accuracy: float) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    dist = distribution(rated)
    charts(dist, by_grade, migration, out)
    cols = ["customer_id", "grade", "reason", "action", "open_amount", "overdue_amount", "max_days_overdue",
            "worst_delay_12m", "late_share_12m", "active_months_12m", "tenure_months"]
    rated.sort_values(["grade", "open_amount"], ascending=[False, False])[cols].round(2).to_csv(out / "ratings.csv", index=False)

    dist_rows = "\n".join(
        f"| **{g}** | {r.customers:,.0f} | {r.share_customers:.0%} | {money(r.exposure)} | {r.share_exposure:.0%} | {ACTIONS[g]} |"
        for g, r in dist.iterrows())
    bt_rows = "\n".join(
        f"| **{g}** | {r.customers:,.0f} | {r.defaults:.0f} | {r.default_rate:.1%} |" for g, r in by_grade.iterrows())
    watch = rated[rated["grade"].isin(["D", "E", "F"])].sort_values("open_amount", ascending=False).head(5)
    watch_rows = "\n".join(
        f"| {r.customer_id} | {r.grade} | {money(r.open_amount)} | {r.max_days_overdue:.0f} | {r.reason} |"
        for r in watch.itertuples())
    t0, t1 = period

    md = f"""# Portfolio credit rating

As of **{rated['as_of'].iloc[0]:%Y-%m-%d}** · Active customers: **{len(rated):,}** · Open exposure: **{money(rated['open_amount'].sum())}**

## Where the portfolio stands

| Grade | Customers | % | Open exposure | % | Credit action |
|---|---:|---:|---:|---:|---|
{dist_rows}

![distribution](distribution.svg)

## Largest exposures in D, E and F

| Customer | Grade | Open exposure | Days overdue | Why |
|---|---|---:|---:|---|
{watch_rows}

## Does the grade predict default?

Customers rated on **{t0:%Y-%m-%d}**, observed until **{t1:%Y-%m-%d}**. Default = an invoice more than 90 days overdue.

| Grade at the start | Customers | Defaulted | Default rate |
|---|---:|---:|---:|
{bt_rows}

Ranking power (Gini, excluding F, whose customers had already defaulted): **{accuracy:.2f}**

![backtest](backtest.svg)

![migration](migration.svg)

<sub>Synthetic data. Thresholds are parameters in policy.py.</sub>
"""
    path = out / "summary.md"
    path.write_text(md, encoding="utf-8")
    return path
