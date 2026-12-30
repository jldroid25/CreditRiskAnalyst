from dataclasses import  dataclass,field
from typing import Dict, List

"""
-------Here is the extended FundCreditAnalyzer script. 

In real-world Wholesale Credit Risk and Credit Portfolio Management (CPM), 
analysts stress-test funds across tiered macro shocks 
(Mild, Severe, and Extreme/GFC-level) Global-Financial-Crisis
and track  two critical thresholds :

1) Bank Revolving Credit Facility Covenants(contract agreements): 
Private lenders enforce tighter buffers 
(typically 165%–175% asset coverage or a 1.35x Debt-to-Equity cap) 
so the bank can freeze undrawn lines or demand collateral before the fund hits statutory insolvency.

2)Liquidity Drain & Drawdown Cascades: 
Under stress, underlying portfolio companies draw down their unfunded revolvers 
at the exact moment the fund's asset values drop; squeezing both sides of the balance sheet.

"""

@dataclass
class CovenantThresholds:
    min_bank_asset_coverage_pct: float = 165.0 #Bank facility trigger (early warning)
    min_statutory_coverage_pct: float = 150.0 #Legal / 1940 Act floor
    max_debt_to_equity: float = 1.35 # Bank Leverage covenant
    min_liquidity_coverage: float = 1.00 # Cash + Undrawn >= Unfunded Commitments

@dataclass
class StressScenario:
    name: str
    asset_writedown_pct: float # % haircut on investment portfolio
    unfunded_draw_pct: float # % of unfunded commitments suddenly drawn by borrowers
    facility_freeze: bool = False # Whether bank lenders freeze undrawn credit lines

@dataclass
class FundBalanceSheet:
    name: str
    fund_type: float
    total_assets: float
    total_debt: float
    other_liabilities: float
    nav: float
    unrestricted_cash: float
    undrawn_facility: float
    unfunded_commitments: float
    covenants: CovenantThresholds = field(default_factory=CovenantThresholds)

class FundCreditAnalyzer:

    def __init__(self, fund: FundBalanceSheet):
        self.fund = fund

    def _compute_metrics(
            self,
            assets: float,
            debt: float,
            other_liab: float,
            nav: float,
            cash: float,
            undrawn: float,
            unfunded: float,
    ) -> Dict[str, float]:
        d_to_e = debt / nav if nav > 0 else float("inf")
        net_assets = assets - other_liab
        coverage = (net_assets / debt) * 100 if debt > 0 else float("inf")
        liq_sources = cash + undrawn
        liq_cov = liq_sources / unfunded if unfunded > 0 else float("inf")

        return {
            "assets": assets,
            "debt": debt,
            "nav": nav,
            "d_to_e": d_to_e,
            "coverage_pct": coverage,
            "liq_coverage": liq_cov,
        }

    def _evaluate_breaches(self, metrics: Dict[str, float]) -> List[str]:
        cov = self.fund.covenants
        breaches = []
        if metrics["nav"] <= 0:
            breaches.append("INSOLVENT (NAV <= 0)")

        if metrics["coverage_pct"] < cov.min_statutory_coverage_pct:
            breaches.append(
                f"STATUTORY BREACH (<{cov.min_statutory_coverage_pct:.0f}%)"
            )

        elif metrics["coverage_pct"] < cov.min_bank_asset_coverage_pct:
            breaches.append(
                f"BANK COVENANT BREACH (<{cov.min_bank_asset_coverage_pct:.0f})"
            )

        if metrics["d_to_e"] > cov.max_debt_to_equity:
            breaches.append(f"LEVERAGE BREACH (>{cov.max_debt_to_equity:.2f}x)")

        if metrics["liq_coverage"] < cov.min_liquidity_coverage:
            breaches.append(
                f"LIQUIDITY SHORTFALL (<{cov.min_liquidity_coverage:.2f}x)"
            )
        return breaches

    def run_stress_tests(self, scenarios: List[StressScenario]) -> List[Dict[str, str]]:
        results = []

        #1. Baseline (Unstressed)
        base = self._compute_metrics(
            self.fund.total_assets,
            self.fund.total_debt,
            self.fund.other_liabilities,
            self.fund.nav,
            self.fund.unrestricted_cash,
            self.fund.undrawn_facility,
            self.fund.unfunded_commitments,
        )
        base_breaches = self._evaluate_breaches(base)
        results.append(self._format_row("Baseline(Current)", base, base_breaches))

        #2. Stressed Scenarios
        for sc in scenarios:
            #Asset write-down hits both Total Assets and Equity (NAV) dollar-for-dollar
            writedown_amt = self.fund.total_assets * (sc.asset_writedown_pct / 100.0)
            stressed_assets = self.fund.total_assets - writedown_amt
            stressed_nav = self.fund.nav - writedown_amt

            #Borrowers draw down unfunded commitments; fund pays using cash first, then debt facility
            new_draws = self.fund.unfunded_commitments * (sc.unfunded_draw_pct / 100.0)
            remaining_unfunded = self.fund.unfunded_commitments - new_draws

            cash_used = min(self.fund.unrestricted_cash, new_draws)
            stressed_cash = self.fund.unrestricted_cash - cash_used
            shortfall_to_debt = new_draws - cash_used

            # Drawn loans become new funded assets (assuming par funding) and increase total debt
            stressed_assets += new_draws
            stressed_debt = self.fund.total_debt + shortfall_to_debt

            # If bank freezes facility on covenant stress, undrawn availability drops to 0
            stressed_undrawn = (
                0.0
                if sc.facility_freeze
                else max(0.0, self.fund.undrawn_facility - shortfall_to_debt)
            )

            m = self._compute_metrics(
                stressed_assets,
                stressed_debt,
                self.fund.other_liabilities,
                stressed_nav,
                stressed_cash,
                stressed_undrawn,
                remaining_unfunded,
            )
            breaches = self._evaluate_breaches(m)
            results.append(self._format_row(sc.name, m, breaches))
        return results

    @staticmethod
    def _format_row(
            label: str, m: Dict[str, float], breaches: List[str]
    ) -> Dict[str, str]:
        return {
            "Scenario": label,
            "NAV ($M)": f"${m['nav']:,.1f}",
            "Debt ($M)": f"${m['debt']:,.1f}",
            "D/E": f"{m['d_to_e']:.2f}x",
            "Asset Cov": f"{m['coverage_pct']:.1f}%",
            "Liq Cov": f"{m['liq_coverage']:.2f}x",
            "Status": " \t ".join(breaches)  if breaches else "PASS",
        }
# --- Execution Example ---
sample_bdc = FundBalanceSheet(
    name="Apex Middle Market Credit Fund",
    fund_type="Private Credit / BDC",
    total_assets=12500.0,
    total_debt=6800.0,
    other_liabilities=300.0,
    nav=5400.0,
    unrestricted_cash=420.0,
    undrawn_facility=1100.0,
    unfunded_commitments=1650.0,
)

stress_scenarios = [
    StressScenario(
        name="Mild Recession (-5% Assets, 20% Draw)",
        asset_writedown_pct=5.0,
        unfunded_draw_pct=20.0,
    ),
    StressScenario(
        name="Credit Crunch (-15% Assets, 50% Draw)",
        asset_writedown_pct=15.0,
        unfunded_draw_pct=50.0,
    ),
    StressScenario(
        name="2008 GFC Shock (-25% Assets, 80% Draw + Freeze)",
        asset_writedown_pct=25.0,
        unfunded_draw_pct=80.0,
        facility_freeze=True,
    ),
]


analyzer = FundCreditAnalyzer(sample_bdc)
report_rows = analyzer.run_stress_tests(stress_scenarios)

print("\n")
# Print formated markdown-style table
headers = list(report_rows[0].keys())
print(" | ".join(headers))
print("-" * 105)
for row in report_rows:
    print("\n")
    print(" | ".join(row.values()))
print("\n")

