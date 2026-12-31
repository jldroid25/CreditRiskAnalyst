# Wholesale Funds Credit & Portfolio Risk Surveillance Engine

An end-to-end **Python + SQLite** portfolio risk surveillance pipeline that stress-tests **$2.9B in simulated bank exposure** across **6 institutional funds** (Private Credit/BDCs and Hedge Funds). Designed to replace manual spreadsheet monitoring with automated covenant checks, Prime Brokerage margin call calculations, ISDA/CSA NAV trigger alerts, and SQL audit logging.

---

## Bank-Wide Portfolio Concentration (SQL Summary)

| Strategy | Fund Count | Bank Exposure ($M) | Portfolio Share |
| :--- | :---: | :---: | :---: |
| **Private Credit** | 3 | $1,870.0M | 64.5% |
| **Global Macro** | 1 | $450.0M | 15.5% |
| **Long/Short Equity** | 1 | $300.0M | 10.3% |
| **Relative Value** | 1 | $280.0M | 9.7% |
| **Total** | **6** | **$2,900.0M** | **100.0%** |

---

## Stress-Test Outputs & Breach Surveillance

### 1. Mild Correction Scenario
**Assumptions:** Asset Shock `-5.0%` | Unfunded Draws `20.0%` | IM Haircut Multiplier `1.15x`

![Mild Correction Dashboard Output](https://github.com/jldroid25/CreditRiskAnalyst/blob/main/1_PRDashboard.png)

| Fund Name | Type | Stressed NAV | Key Metric | Status |
| :--- | :--- | :---: | :--- | :--- |
| Apex Middle Market Credit | BDC | $4,775.0M | Cov: 179.5% | `PASS` |
| Granite Direct Lending III | BDC | $2,690.0M | Cov: 162.9% | `COVENANT_BREACH` |
| Nordic Infrastructure Debt | BDC | $3,180.0M | Cov: 220.0% | `PASS` |
| Vanguardia Alpha L/S | HEDGE_FUND | $510.0M | Margin Call: $8.8M | `MARGIN_CALL` \| `NAV_TRIGGER_ATE` |
| Meridian Macro Partners | HEDGE_FUND | $690.0M | Margin Call: $54.8M | `MARGIN_CALL` \| `NAV_TRIGGER_ATE` |
| Kestrel Relative Value | HEDGE_FUND | $220.0M | Margin Call: $77.7M | `MARGIN_CALL` \| `NAV_TRIGGER_ATE` \| `NAV_FLOOR_BREACH` |

### 2. Credit Crunch 2020 Scenario
**Assumptions:** Asset Shock `-15.0%` | Unfunded Draws `50.0%` | IM Haircut Multiplier `1.4x`

![Credit Crunch 2020 Dashboard Output](https://github.com/jldroid25/CreditRiskAnalyst/blob/main/2_PRDashboard.png)

| Fund Name | Type | Stressed NAV | Key Metric | Status |
| :--- | :--- | :---: | :--- | :--- |
| Apex Middle Market Credit | BDC | $3,525.0M | Cov: 158.9% | `COVENANT_BREACH` |
| Granite Direct Lending III | BDC | $1,870.0M | Cov: 143.9% | `STATUTORY_BREACH` |
| Nordic Infrastructure Debt | BDC | $2,540.0M | Cov: 201.4% | `PASS` |
| Vanguardia Alpha L/S | HEDGE_FUND | $330.0M | Margin Call: $69.3M | `MARGIN_CALL` \| `NAV_TRIGGER_ATE` \| `NAV_FLOOR_BREACH` |
| Meridian Macro Partners | HEDGE_FUND | $270.0M | Margin Call: $161.0M | `MARGIN_CALL` \| `NAV_TRIGGER_ATE` \| `NAV_FLOOR_BREACH` |
| Kestrel Relative Value | HEDGE_FUND | -$340.0M | Margin Call: $137.2M | `MARGIN_CALL` \| `NAV_TRIGGER_ATE` \| `NAV_FLOOR_BREACH` |

---

## Role-Specific Capabilities Demonstrated

### Risk Analytics & Reporting Analyst
* **Relational Schema & Audit Trail:** Designed normalized SQLite tables (`funds`, `covenants`, `stress_scenarios`, and `breach_logs`) to persist multi-fund exposure data, contractual limits, and timestamped exception histories.
* **Automated SQL Concentration Reporting:** Replaced manual spreadsheet aggregation with SQL `GROUP BY` queries calculating strategy-level exposure and percentage share across **$2.9B** in total commitments.
* **Exception-Based Reporting:** Automated severity classification (`PASS`, `COVENANT_BREACH`, `STATUTORY_BREACH`, `MARGIN_CALL`, `NAV_TRIGGER_ATE`, `NAV_FLOOR_BREACH`) to surface escalated positions immediately.

### Credit Portfolio Management (CPM) Analyst
* **Cross-Strategy Macro Stress Testing:** Modeled how the same macro shock affects **Private Credit / BDCs** (asset write-downs combined with revolver drawdowns squeezing asset coverage) differently than **Hedge Funds** (leveraged mark-to-market losses, margin calls, and NAV triggers).
* **Concentration Risk Visibility:** Flagged that **Private Credit** represents **64.5%** (`$1,870.0M`) of total portfolio exposure highlighting sector concentration before systemic shocks occur.
* **Covenant vs. Statutory Early Warnings:** Distinguished bank-level covenant breaches (`<165%` asset coverage, such as *Granite Direct Lending III* at `162.9%` in a mild correction) from critical statutory breaches (`<150%`, such as *Granite* dropping to `143.9%` in a credit crunch).

### Prime Brokerage Risk Analyst
* **Dynamic Margin Multiplier Shocks:** Simulated Initial Margin (IM) haircut expansion (`1.15x` in a mild correction vs. `1.4x` in a credit crunch) to quantify procyclical margin deficits across leveraged hedge funds.
* **Liquidity & Short-Squeeze Dynamics:** Tracked simultaneous NAV erosion and escalating margin calls most notably *Kestrel Relative Value* swinging to `-$340.0M` stressed NAV with a `$137.2M` margin deficit under severe stress.
* **ISDA / CSA Trigger Escalation:** Paired daily margin monitoring with **Additional Termination Events (ATEs)** and hard NAV floors to show when a Prime Broker escalates from collecting variation margin to exercising close-out rights.

---

## How to Run Locally

```bash
python portfolioRiskDashboard.py
