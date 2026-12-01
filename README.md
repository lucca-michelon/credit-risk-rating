# Credit Risk Rating for B2B Customers

Rates every customer of a B2B company from **A to F** using only their payment history: how late they pay and how often. Each grade comes with the reason and the credit action to take. A backtest checks that the grades actually predict who defaults.

```bash
python -m risk_rating --invoices invoices.csv
```

➡️ **[See the output for a sample portfolio](examples/output/summary.md)** (synthetic data: 2,500 customers, 5 years of invoices)

---

## Impact

At Visagio, I built this for a global consumer goods company's B2B operation in Canada. The company sold on credit terms to thousands of small retailers, and Canada has no consolidated credit bureau for small businesses comparable to Brazil's Serasa. The commercial team had no objective way to decide who should keep buying on credit.

- **Covered the entire Canadian customer base**, thousands of customers, rated automatically and updated in real time as payments came in.
- **Used 5 years of purchase and payment history**, following the client's global credit risk policy.
- **Adopted by the commercial team.** I trained the whole team to use the ratings in their day-to-day credit decisions.

The original was built in Power BI on the client's data. This repository rebuilds the logic in Python on synthetic data and adds the backtest and migration analysis a risk team would ask for.

## How a customer gets a grade

The rules read like a credit policy, not a black box: anyone on the commercial team can check why a customer got a grade ([policy.py](risk_rating/policy.py)).

| Grade | Rule (last 12 months) | Credit action |
|---|---|---|
| **A** | Paid at most 10 days late, and late on at most 10% of invoices | Standard terms, eligible for a higher limit |
| **B** | Paid 11 to 30 days late, or late on 10% to 25% of invoices | Standard terms |
| **C** | Paid 31 to 60 days late, or late on 25% to 50% of invoices | Keep limit, monitor monthly |
| **D** | Paid more than 60 days late, or late on over half of invoices | Reduce limit, no new orders while overdue |
| **E** | Invoice 61 to 90 days overdue, or paid more than 90 days late | Cash on delivery |
| **F** | Invoice more than 90 days overdue | Block new orders, send to collections |

Two dimensions drive the grade:
- **Severity:** the worst delay, counting both invoices paid late and invoices still open.
- **Recurrence:** the share of invoices paid more than 15 days late.

Customers with less than 6 months of history, or fewer than 3 months with purchases, can't be rated above C, however clean their record is. Every threshold is a parameter, so the policy can follow each company's risk appetite.

All features are computed **as of a date**, using only invoices and payments known at that moment ([features.py](risk_rating/features.py)). That's what makes the rating usable in real time and honest to backtest.

## Does it work?

The sample portfolio is rated as of June 30, 2025, and observed for the next 6 months ([backtest.py](risk_rating/backtest.py)):

![backtest](examples/output/backtest.svg)

| Grade | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|
| Default rate in the next 6 months | 0.0% | 0.5% | 10.3% | 22.1% | 51.8% |

Default rates rise at every step from A to E, and the grades rank risk with a **Gini of 0.78** (F is excluded because its customers have already defaulted). The migration matrix shows good customers are stable: 95% of A customers are still A six months later.

![migration](examples/output/migration.svg)

## Output

| File | What it is |
|---|---|
| `ratings.csv` | One row per customer: grade, reason, credit action, exposure, days overdue and the features behind the grade. |
| `summary.md` | Portfolio by grade, largest exposures in D–F, backtest and migration. |
| `*.svg` | Charts. |

## Run it

```bash
pip install -r requirements.txt

python -m risk_rating                                   # synthetic portfolio
python -m risk_rating --invoices my_invoices.csv        # customer_id, invoice_id, issue_date, due_date, paid_date, amount
python -m risk_rating --as-of 2025-06-30 --horizon 12   # rate at a past date, longer backtest

python -m pytest -q
```

## Stack

Python · pandas · matplotlib · pytest (originally Power BI)
