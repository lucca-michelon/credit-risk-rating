# Portfolio credit rating

As of **2025-12-31** · Active customers: **2,436** · Open exposure: **$12.7M**

## Where the portfolio stands

| Grade | Customers | % | Open exposure | % | Credit action |
|---|---:|---:|---:|---:|---|
| **A** | 1,068 | 44% | $5.5M | 43% | Standard terms, eligible for higher limit |
| **B** | 472 | 19% | $2.1M | 16% | Standard terms |
| **C** | 457 | 19% | $2.4M | 19% | Keep limit, monitor monthly |
| **D** | 202 | 8% | $981k | 8% | Reduce limit, no new orders while overdue |
| **E** | 167 | 7% | $1.3M | 10% | Cash on delivery |
| **F** | 70 | 3% | $542k | 4% | Block new orders, send to collections |

![distribution](distribution.svg)

## Largest exposures in D, E and F

| Customer | Grade | Open exposure | Days overdue | Why |
|---|---|---:|---:|---|
| C02162 | E | $46k | 68 | Invoice 61-90 days overdue, or paid more than 90 days late |
| C02421 | E | $46k | 83 | Invoice 61-90 days overdue, or paid more than 90 days late |
| C01318 | E | $38k | 20 | Invoice 61-90 days overdue, or paid more than 90 days late |
| C01181 | F | $35k | 202 | Invoice more than 90 days overdue |
| C01143 | E | $34k | 85 | Invoice 61-90 days overdue, or paid more than 90 days late |

## Does the grade predict default?

Customers rated on **2025-06-30**, observed until **2025-12-30**. Default = an invoice more than 90 days overdue.

| Grade at the start | Customers | Defaulted | Default rate |
|---|---:|---:|---:|
| **A** | 964 | 0 | 0.0% |
| **B** | 425 | 2 | 0.5% |
| **C** | 542 | 56 | 10.3% |
| **D** | 195 | 43 | 22.1% |
| **E** | 83 | 43 | 51.8% |
| **F** | 49 | 49 | 100.0% |

Ranking power (Gini, excluding F, whose customers had already defaulted): **0.78**

![backtest](backtest.svg)

![migration](migration.svg)

<sub>Synthetic data. Thresholds are parameters in policy.py.</sub>
