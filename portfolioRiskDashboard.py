import sqlite3
from datetime import datetime
from typing import List, Tuple

DB_NAME = "portfolio_risk.db"

"""
1) Week 4 brings everything together into:  
an end-to-end Portfolio Risk  Surveillance Pipeline, 

the exact type of system a Risk Analytics & Reporting Analyst 
or Credit Portfolio Management (CPM) Analyst 

builds and maintains.
-------------    -----------

2) 
    Complete Week 4 Python + SQLite Pipeline
This single self-contained script initializes the SQLite database, 
seeds a realistic 6-fund institutional portfolio (~$4.5B+ in bank exposure), 
runs two macro stress scenarios, persists all breaches to breach_logs, 
and prints an executive CPM dashboard.

"""
class PortfolioRiskDashboard:

    def __init__(self, db_path: str = DB_NAME):
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.create_schema()

    def create_schema(self) -> None:
        cur = self.conn.cursor()
        cur.executescript("""
                          CREATE TABLE IF NOT EXISTS funds (
                                                               fund_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                                               fund_name TEXT UNIQUE NOT NULL,
                                                               fund_type TEXT NOT NULL, -- 'BDC' or 'HEDGE_FUND'
                                                               strategy TEXT NOT NULL,
                                                               bank_exposure REAL NOT NULL, -- Bank's credit/loan/PB exposure ($M)
                                                               total_assets REAL NOT NULL,
                                                               total_debt REAL NOT NULL,
                                                               nav REAL NOT NULL,
                                                               unrestricted_cash REAL DEFAULT 0,
                                                               undrawn_facility REAL DEFAULT 0,
                                                               unfunded_commitments REAL DEFAULT 0,
                                                               posted_collateral REAL DEFAULT 0,
                                                               required_im REAL DEFAULT 0,
                                                               month_start_nav REAL NOT NULL
                          );

                          CREATE TABLE IF NOT EXISTS covenants (
                                                                   fund_id INTEGER PRIMARY KEY,
                                                                   min_asset_cov_pct REAL DEFAULT 165.0,
                                                                   max_d_to_e REAL DEFAULT 1.35,
                                                                   max_monthly_nav_drop_pct REAL DEFAULT 15.0,
                                                                   hard_nav_floor REAL DEFAULT 250.0,
                                                                   FOREIGN KEY (fund_id) REFERENCES funds(fund_id)
                              );

                          CREATE TABLE IF NOT EXISTS stress_scenarios (
                                                                          scenario_name TEXT PRIMARY KEY,
                                                                          asset_shock_pct REAL NOT NULL,        -- e.g. -15.0 for -15%
                                                                          unfunded_draw_pct REAL NOT NULL,      -- e.g. 50.0 for 50% draw
                                                                          im_haircut_multiplier REAL NOT NULL   -- e.g. 1.35x IM spike on stress
                          );

                          CREATE TABLE IF NOT EXISTS breach_logs (
                                                                     log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                                                                     run_timestamp TEXT NOT NULL,
                                                                     scenario_name TEXT NOT NULL,
                                                                     fund_name TEXT NOT NULL,
                                                                     breach_type TEXT NOT NULL,
                                                                     severity TEXT NOT NULL, -- 'WARNING' or 'CRITICAL'
                                                                     details TEXT NOT NULL
                          );
                          """)
        self.conn.commit()

    def seed_sample_data(self) -> None:
        cur = self.conn.cursor()
        # Seed 6 institutional funds ($ in millions)
        sample_funds = [
            ("Apex Middle Market Credit", "BDC", "Private Credit", 850.0, 12500.0, 6800.0, 5400.0, 420.0, 1100.0, 1650.0, 0.0, 0.0, 5400.0),
            ("Granite Direct Lending III", "BDC", "Private Credit", 620.0, 8200.0, 4900.0, 3100.0, 200.0, 600.0, 950.0, 0.0, 0.0, 3150.0),
            ("Nordic Infrastructure Debt", "BDC", "Private Credit", 400.0, 6400.0, 2800.0, 3500.0, 500.0, 900.0, 400.0, 0.0, 0.0, 3500.0),
            ("Vanguardia Alpha L/S", "HEDGE_FUND", "Long/Short Equity", 300.0, 1800.0, 1200.0, 600.0, 120.0, 0.0, 0.0, 85.0, 62.0, 610.0),
            ("Meridian Macro Partners", "HEDGE_FUND", "Global Macro", 450.0, 4200.0, 3300.0, 900.0, 210.0, 0.0, 0.0, 130.0, 115.0, 920.0),
            ("Kestrel Relative Value", "HEDGE_FUND", "Relative Value", 280.0, 5600.0, 5100.0, 500.0, 80.0, 0.0, 0.0, 105.0, 98.0, 510.0),
        ]
        cur.executemany("""
                        INSERT OR IGNORE INTO funds (
                fund_name, fund_type, strategy, bank_exposure, total_assets,
                total_debt, nav, unrestricted_cash, undrawn_facility,
                unfunded_commitments, posted_collateral, required_im, month_start_nav
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, sample_funds)

        # Assign default covenants
        cur.execute("SELECT fund_id, fund_type, nav FROM funds")
        for row in cur.fetchall():
            floor = row["nav"] * 0.70 if row["fund_type"] == "HEDGE_FUND" else 0.0
            cur.execute("""
                        INSERT OR IGNORE INTO covenants (
                    fund_id, min_asset_cov_pct, max_d_to_e,
                    max_monthly_nav_drop_pct, hard_nav_floor
                ) VALUES (?, 165.0, 1.35, 15.0, ?)
                        """, (row["fund_id"], floor))

        # Seed macro stress scenarios
        scenarios = [
            ("Mild_Correction", -5.0, 20.0, 1.15),
            ("Credit_Crunch_2020", -15.0, 50.0, 1.40),
        ]
        cur.executemany("""
                        INSERT OR IGNORE INTO stress_scenarios (
                scenario_name, asset_shock_pct, unfunded_draw_pct, im_haircut_multiplier
            ) VALUES (?, ?, ?, ?)
                        """, scenarios)
        self.conn.commit()

    def run_stress_pipeline(self, scenario_name: str) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT * FROM stress_scenarios WHERE scenario_name = ?",
            (scenario_name,),
        )
        sc = cur.fetchone()
        if not sc:
            raise ValueError(f"Scenario '{scenario_name}' not found.")

        cur.execute("""
                    SELECT f.*, c.min_asset_cov_pct, c.max_d_to_e,
                           c.max_monthly_nav_drop_pct, c.hard_nav_floor
                    FROM funds f
                             JOIN covenants c ON f.fund_id = c.fund_id
                    """)
        funds = cur.fetchall()
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        breaches_to_log: List[Tuple] = []

        print(f"\n{'='*90}")
        print(f"EXECUTIVE RISK DASHBOARD | SCENARIO: {scenario_name}")
        print(
            f"Assumptions: Asset Shock {sc['asset_shock_pct']}% | "
            f"Unfunded Draws {sc['unfunded_draw_pct']}% | "
            f"IM Haircut Multiplier {sc['im_haircut_multiplier']}x"
        )
        print(f"{'='*90}")
        print(
            f"{'Fund Name':<28} | {'Type':<10} | {'Stressed NAV':>12} | "
            f"{'Key Metric':<18} | {'Status'}"
        )
        print("-" * 90)

        for f in funds:
            shock_amt = f["total_assets"] * (sc["asset_shock_pct"] / 100.0)
            stressed_assets = f["total_assets"] + shock_amt
            stressed_nav = f["nav"] + shock_amt
            alerts = []

            if f["fund_type"] == "BDC":
                # Private Credit / BDC covenant check
                new_draws = f["unfunded_commitments"] * (sc["unfunded_draw_pct"] / 100.0)
                cash_used = min(f["unrestricted_cash"], new_draws)
                stressed_debt = f["total_debt"] + (new_draws - cash_used)
                stressed_assets += new_draws
                asset_cov = (stressed_assets / stressed_debt) * 100 if stressed_debt > 0 else 999.0
                key_metric = f"Cov: {asset_cov:.1f}%"

                if asset_cov < 150.0:
                    alerts.append(("STATUTORY_BREACH", "CRITICAL", f"Asset Cov {asset_cov:.1f}% < 150%"))
                elif asset_cov < f["min_asset_cov_pct"]:
                    alerts.append(("COVENANT_BREACH", "WARNING", f"Asset Cov {asset_cov:.1f}% < {f['min_asset_cov_pct']:.0f}%"))

            else:
                # Hedge Fund Prime Brokerage margin & ISDA NAV Trigger check
                stressed_im = f["required_im"] * sc["im_haircut_multiplier"]
                mtm_loss = abs(shock_amt) * 0.25  # Proxy derivative MtM loss (~25% of gross drop)
                eff_collateral = max(0.0, f["posted_collateral"] - mtm_loss)
                margin_deficit = max(0.0, stressed_im - eff_collateral)
                key_metric = f"Margin Call: ${margin_deficit:.1f}M"

                if margin_deficit > 0:
                    sev = "CRITICAL" if margin_deficit > 50.0 else "WARNING"
                    alerts.append(("MARGIN_CALL", sev, f"Deficit ${margin_deficit:.1f}M"))

                monthly_drop_pct = ((f["month_start_nav"] - stressed_nav) / f["month_start_nav"]) * 100
                if monthly_drop_pct >= f["max_monthly_nav_drop_pct"]:
                    alerts.append(("NAV_TRIGGER_ATE", "CRITICAL", f"Monthly Drop -{monthly_drop_pct:.1f}%"))

                if stressed_nav < f["hard_nav_floor"]:
                    alerts.append(("NAV_FLOOR_BREACH", "CRITICAL", f"NAV ${stressed_nav:.1f}M < Floor ${f['hard_nav_floor']:.1f}M"))

            status_str = "PASS" if not alerts else " | ".join(a[0] for a in alerts)
            print(
                f"{f['fund_name']:<28} | {f['fund_type']:<10} | "
                f"${stressed_nav:>10,.1f}M | {key_metric:<18} | {status_str}"
            )

            for b_type, sev, detail in alerts:
                breaches_to_log.append((ts, scenario_name, f["fund_name"], b_type, sev, detail))

        if breaches_to_log:
            cur.executemany("""
                            INSERT INTO breach_logs (
                                run_timestamp, scenario_name, fund_name, breach_type, severity, details
                            ) VALUES (?, ?, ?, ?, ?, ?)
                            """, breaches_to_log)
            self.conn.commit()

    def print_concentration_report(self) -> None:
        """SQL aggregation showing bank-wide credit exposure by fund strategy."""
        cur = self.conn.cursor()
        cur.execute("""
                    SELECT
                        strategy,
                        COUNT(*) AS fund_count,
                        SUM(bank_exposure) AS total_exposure,
                        ROUND(SUM(bank_exposure) * 100.0 / (SELECT SUM(bank_exposure) FROM funds), 1) AS pct_share
                    FROM funds
                    GROUP BY strategy
                    ORDER BY total_exposure DESC
                    """)
        print("\n--- Bank-Wide Portfolio Concentration (SQL Summary) ---")
        for row in cur.fetchall():
            print(
                f"{row['strategy']:<20} | Funds: {row['fund_count']} | "
                f"Exposure: ${row['total_exposure']:>7,.1f}M ({row['pct_share']}%)"
            )

    def close(self) -> None:
        self.conn.close()


if __name__ == "__main__":
    dashboard = PortfolioRiskDashboard()
    dashboard.seed_sample_data()
    dashboard.print_concentration_report()
    dashboard.run_stress_pipeline("Mild_Correction")
    dashboard.run_stress_pipeline("Credit_Crunch_2020")
    dashboard.close()