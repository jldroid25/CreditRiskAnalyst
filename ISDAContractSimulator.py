from dataclasses import dataclass
from typing import List

"""
-------Week 3 Python Build: ISDA / CSA & NAV Trigger Simulator
This simulator tracks a hedge fund over a volatile 5-day period, calculating:
- Daily Variation Margin (VM) calls subject to Threshold,
- Minimum Transfer Amount (MTA),
- and rounding.

- Total Bank Exposure
(MtM + Independent Amount vs. Posted Collateral).

- Rolling NAV Trigger breaches
(Monthly, Quarterly, and Hard NAV Floor).
"""

@dataclass
class CSATerms:
    independent_amount: float # Upfront Initial Margin ($M)
    threshold: float = 0.0 # Unsecured credit limit ($M) - usually $0 for hedge funds
    mta: float = 0.5 # Minimum Transfer Amount ($M)
    rounding: float = 0.1 # Round margin calls to nearest $100k ($0.1M)

@dataclass
class NAVTriggerRules:
    max_monthly_drop_pct: float = 15.0 # Additional Termination Events (ATE) if NAV falls >= 15% from month-start
    max_quarterly_drop_pct: float = 20.0 # ATE if NAV falls >= 20% from quarter-start
    min_nav_floor: float = 250.0 # Hard floor ($M) - protects against massive redemptions

@dataclass
class DailySnapshot:
    day: int
    fund_nav: float # Fund's total Net Asset Value ($M)
    mtm_owed_to_bank: float # Positive = fund owes bank money on OTC derivatives

class ISDAContractSimulator:

    def __init__(self,
                 fund_name: str,
                 month_start_nav: float,
                 quarter_start_nav: float,
                 csa: CSATerms,
                 triggers: NAVTriggerRules,
                 ):
        self.fund_name = fund_name
        self.month_start_nav = month_start_nav
        self.quarter_start_nav = quarter_start_nav
        self.csa = csa
        self.triggers = triggers
        # Fund starts having posted its required Independent Amount (Initial Margin)
        self.posted_collateral = csa.independent_amount

    def _round_up(self, amount: float, step: float) -> float:
        if step <= 0:
            return amount
        return round((amount + step - 1e-9) // step * step, 4)

    def _check_nav_triggers(self, nav: float) -> List[str]:
        alerts = []
        monthly_drop = ((self.month_start_nav - nav) / self.month_start_nav) * 100
        quarterly_drop = ((self.quarter_start_nav - nav) / self.quarter_start_nav) * 100

        if monthly_drop >= self.triggers.max_monthly_drop_pct:
            alerts.append(
                f"MONTHLY NAV TRIGGER BREACH (-{monthly_drop:.1f}% >= -{self.triggers.max_monthly_drop_pct:.0f}%)"
            )
        if quarterly_drop >= self.triggers.max_quarterly_drop_pct:
            alerts.append(
                f"QUARTERLY NAV TRIGGER BREACH (-{quarterly_drop:.1f}% >= -{self.triggers.max_quarterly_drop_pct:.0f}%)")

        if nav < self.triggers.min_nav_floor:
            alerts.append(
                f"HARD NAV FLOOR BREACH (${nav:.1f}M < ${self.triggers.min_nav_floor:.1f}M)"
        )
        return alerts

    def simulate(self, history: List[DailySnapshot]) -> None:
        print(f"=== ISDA / CSA Surveillance Report: {self.fund_name} ===")
        print(f"CSA Terms: IA=${self.csa.independent_amount:.1f}M | "f"" f"Threshold=${self.csa.threshold:.1f}M | MTA=${self.csa.mta:.1f}M\n")
        for snap in history:
            # Total required collateral = Independent Amount + max(0, MtM owed to bank - Threshold)
            credit_exposure_above_threshold = max(
            0.0, snap.mtm_owed_to_bank - self.csa.threshold
        )
        required_collateral = (
            self.csa.independent_amount + credit_exposure_above_threshold
        )
        raw_call = required_collateral - self.posted_collateral

        #Apply minimum Transfer Amount (MTA)
        margin_call = 0.0
        call_status = "No Call (Below MTA)" if abs(raw_call) > 0 else "Flat"
        if raw_call >= self.csa.mta:
            margin_call = self._round_up(raw_call, self.csa.rounding)
            self.posted_collateral += margin_call
            call_status = f"CALL FUND: + ${margin_call:.2f}M"
        elif raw_call <= -self.csa.mta:
            # Return excess collateral if MtM swings in fund's favor
            return_amt = self._round_up(abs(raw_call), self.csa.rounding)
            self.posted_collateral -= return_amt
            call_status = f"RETURN TO FUND: -${return_amt:.2f}M"

        #Check NAV Triggers (ATEs)
        ate_alerts = self._check_nav_triggers(snap.fund_nav)
        trigger_str = " | ".join(ate_alerts) if ate_alerts else "OK"

        print(
            f"Day {snap.day} | NAV: ${snap.fund_nav:>6.1f}M | "
            f"Bank MtM: ${snap.mtm_owed_to_bank:>5.1f}M | "
            f"Collateral: ${self.posted_collateral:>5.1f}M | "
            f"{call_status:<24} | ATEs: {trigger_str}"
        )

# --- Example Simulation: 5-Day Hedge Fund Drawdown ($ in millions) ---
csa = CSATerms(independent_amount=10.0, threshold=0.0, mta=0.5, rounding=0.1)
triggers = NAVTriggerRules(
    max_monthly_drop_pct=15.0, max_quarterly_drop_pct=20.0, min_nav_floor=250.0
)

sim = ISDAContractSimulator(
    fund_name="Vanguardia Macro Fund",
    month_start_nav=320.0,
    quarter_start_nav=340.0,
    csa=csa,
    triggers=triggers,
)

five_day_tape = [
    DailySnapshot(day=1, fund_nav=318.0, mtm_owed_to_bank=0.3),  # Below $0.5M MTA
    DailySnapshot(day=2, fund_nav=305.0, mtm_owed_to_bank=3.2),  # Triggers VM call
    DailySnapshot(day=3, fund_nav=282.0, mtm_owed_to_bank=8.7),  # Stress accelerating
    DailySnapshot(day=4, fund_nav=268.0, mtm_owed_to_bank=14.5), # Breaches -15% Monthly & -20% Quarterly
    DailySnapshot(day=5, fund_nav=242.0, mtm_owed_to_bank=19.2), # Breaches $250M Hard Floor
]

sim.simulate(five_day_tape)

"""
What Happens in Practice on Day 4 & Day 5:
Day 1: 
Bank MtM rises to $0.3M, which is below the $0.5M MTA, 
so no wire is sent, avoiding unnecessary operational friction.


Day 4: 
Even if the fund wires the $5.8M Variation Margin on time, 
the Monthly (-16.3%) and Quarterly (-21.2%) NAV Triggers fire. 

As the Credit Officer, you immediately escalate to the Senior Credit Officer 
and Trading Desk to decide whether to waive with stricter terms 
(e.g., doubling the Independent Amount from $10M to $20M)

 or terminate the ISDA and close out positions.


Day 5: 
Once the Hard NAV Floor ($250M) is breached, 

the bank typically exercises close-out rights immediately, 
offsetting any winning and losing trades under the ISDA Master Agreement 
and seizing the posted collateral ($29.2M) to cover the $19.2M MtM plus any liquidation slippage.

"""