from dataclasses import dataclass
from typing import Dict, List


""" 
In a short squeeze (similar to January 2021 or crowded multi-strategy unwinds), 
a Long/Short hedge fund suffers a simultaneous two-front loss:

1- Long Book Plunges: 
The fund's long positions drop sharply as other funds 
de-gross and dump the same crowded longs.


2-  Short Hedge Spikes Upward: 
The fund's short positions rally aggressively, 
creating mark-to-market losses on the short side 
and actually increasing the market value of the short liability,

which drives Gross Exposure, 
and Required Margin higher at the exact moment collateral is shrinking.

--------

Below is the simulation extending your PrimeBrokerageMarginEngine2. 

It fixes a subtle real-world detail in Position accounting 
(supporting distinct shock profiles) 
and runs a side-by-side comparison showing how a 'short squeeze' triggers 
a "much larger margin call" than a "normal down-market shock".

"""

@dataclass
class Position:
    ticker: str
    asset_class: str  # "LargeCap", "MidCap", "SmallCap", "CorpBond"
    side: str  # "LONG" or "SHORT"
    market_value: float  # Absolute dollar value ($M)
    avg_daily_volume: float  # 30-day Average Daily Trading Volume ($M)
    daily_return_shock: float = 0.0  # Price move (e.g., -0.15 for -15%, +0.35 for +35%)


class PrimeBrokerageMarginEngine3:

    BASE_HAIRCUTS = {
        "LargeCap": 0.15,
        "MidCap": 0.25,
        "SmallCap": 0.40,
        "CorpBond": 0.10,
    }

    def __init__(self, fund_name: str, posted_collateral_cash: float):
        self.fund_name = fund_name
        self.posted_collateral = posted_collateral_cash

    def _calculate_position_haircut(
            self, pos: Position, gross_book_value: float
    ) -> Dict[str, float]:
        base_rate = self.BASE_HAIRCUTS.get(pos.asset_class, 0.30)

        # 1. Concentration Add-On
        weight = pos.market_value / gross_book_value if gross_book_value > 0 else 0.0
        conc_addon = 0.20 if weight > 0.25 else (0.10 if weight > 0.15 else 0.0)

        # 2. Liquidity Add-On (Days-to-Liquidate at max 20% of ADV/day)
        liq_cap_per_day = pos.avg_daily_volume * 0.20
        days_to_liq = (
            pos.market_value / liq_cap_per_day if liq_cap_per_day > 0 else 99.0
        )
        liq_addon = 0.25 if days_to_liq > 5.0 else (0.10 if days_to_liq > 2.0 else 0.0)

        base_margin = pos.market_value * base_rate
        addon_margin = pos.market_value * (conc_addon + liq_addon)
        total_haircut_rate = min(1.0, base_rate + conc_addon + liq_addon)

        return {
            "ticker": pos.ticker,
            "side": pos.side,
            "mv": pos.market_value,
            "weight_pct": weight * 100,
            "days_to_liq": days_to_liq,
            "base_margin": base_margin,
            "addon_margin": addon_margin,
            "total_haircut_pct": total_haircut_rate * 100,
            "req_margin": min(pos.market_value, base_margin + addon_margin),
        }

    #for totaling the remaining assets in case of fund collapse/bankrupcy
    def _compute_netting_credit(
            self,
            positions: List[Position],
            breakdown: List[Dict[str, float]],
            stress_correlation_breakdown: bool,
            normal_offset_pct: float = 0.35,
    ) -> Dict[str, float]:
        long_mv = sum(p.market_value for p in positions if p.side == "LONG")
        short_mv = sum(p.market_value for p in positions if p.side == "SHORT")
        #Matched Hedged Exposure: Calculates the dollar overlap between Long and Short books
        matched_exposure = min(long_mv, short_mv)

        gross_mv = long_mv + short_mv
        total_base_margin = sum(item["base_margin"] for item in breakdown)
        avg_base_rate = total_base_margin / gross_mv if gross_mv > 0 else 0.0

        hedged_base_margin = (matched_exposure * 2.0) * avg_base_rate
        applied_offset_pct = 0.0 if stress_correlation_breakdown else normal_offset_pct
        netting_credit = hedged_base_margin * applied_offset_pct

        return {
            "long_mv": long_mv,
            "short_mv": short_mv,
            "matched_exposure": matched_exposure,
            "applied_offset_pct": applied_offset_pct * 100,
            "netting_credit": netting_credit,
        }

    def evaluate_portfolio(
            self,
            positions: List[Position],
            apply_shock: bool = False,
            #Stress Regime Switch: if "True" the netting credit collapses (from 35% -> 0%), &
            # forcing the fund to post margin on a gross basis
            # right after taking an overnight mark-to-market loss."""
            stress_correlation_breakdown: bool = False,
    ) -> Dict:
        adjusted_positions = []
        long_pnl = 0.0
        short_pnl = 0.0

        for p in positions:
            if apply_shock and p.daily_return_shock != 0.0:
                direction = 1.0 if p.side == "LONG" else -1.0
                pos_pnl = p.market_value * p.daily_return_shock * direction
                #Update

                if p.side == "LONG":
                    long_pnl += pos_pnl
                else:
                    short_pnl += pos_pnl
                # Short liability GROWS when the underlying stock price spikes (+shock)
                new_mv = max(0.0, p.market_value * (1.0 + p.daily_return_shock))
            else:
                new_mv = p.market_value

            adjusted_positions.append(
                Position(
                    ticker=p.ticker,
                    asset_class=p.asset_class,
                    side=p.side,
                    market_value=new_mv,
                    avg_daily_volume=p.avg_daily_volume,
                )
            )

        pnl_impact = long_pnl + short_pnl
        gross_book = sum(p.market_value for p in adjusted_positions)
        breakdown = [
            self._calculate_position_haircut(p, gross_book)
            for p in adjusted_positions
        ]

        gross_im = sum(item["req_margin"] for item in breakdown)
        netting = self._compute_netting_credit(
            adjusted_positions,
            breakdown,
            stress_correlation_breakdown=stress_correlation_breakdown,
        )

        net_required_im = max(0.0, gross_im - netting["netting_credit"])
        effective_collateral = self.posted_collateral + pnl_impact
        excess_or_deficit = effective_collateral - net_required_im

        return {
            "gross_exposure": gross_book,
            #Update
            "long_mv": netting["long_mv"],
            "short_mv": netting["short_mv"],
            "long_pnl": long_pnl,
            "short_pnl": short_pnl,

            "pnl_impact": pnl_impact,
            "gross_im": gross_im,
            "netting_credit": netting["netting_credit"],
            "applied_offset_pct": netting["applied_offset_pct"],
            "net_required_im": net_required_im,
            "effective_collateral": effective_collateral,
            "margin_call": abs(excess_or_deficit) if excess_or_deficit < 0 else 0.0,
            "excess_margin": max(0.0, excess_or_deficit),
            "positions": breakdown,
        }


# --- Scenario Setup: Short-Squeeze Shock ($ in millions) ---
# Notice how the Long book drops (-8% to -18%) while the Short hedge SPIKES (+35%)
squeeze_positions = [
    Position("AAPL", "LargeCap", "LONG", 40.0, avg_daily_volume=8000.0, daily_return_shock=-0.08),
    Position("NVDA", "LargeCap", "LONG", 35.0, avg_daily_volume=12000.0, daily_return_shock=-0.12),
    Position("SMCI_PROXY", "MidCap", "LONG", 45.0, avg_daily_volume=40.0, daily_return_shock=-0.18),
    Position("IWM_HEDGE", "LargeCap", "SHORT", 30.0, avg_daily_volume=5000.0, daily_return_shock=+0.35),
]

pb_engine = PrimeBrokerageMarginEngine3(
    #fund_name="Vanguardia Alpha L/S Fund", posted_collateral_cash=42.0
    fund_name="Vanguardia Alpha L/S Fund", posted_collateral_cash=10.0
)

scenarios = [
    ("T-0: Calm Baseline (Netting Active)", False, False),
    ("T+1: Short Squeeze (Netting Holds)", True, False),
    ("T+1: Short Squeeze + Correlation Breakdown", True, True),
]

for label, shock_flag, breakdown_flag in scenarios:
    res = pb_engine.evaluate_portfolio(
        squeeze_positions,
        apply_shock=shock_flag,
        stress_correlation_breakdown=breakdown_flag,
    )
    print(f"\n=== {label} ===")
    print(
        f"Long Book: ${res['long_mv']:.2f}M (PnL: ${res['long_pnl']:+.2f}M) | "
        f"Short Book: ${res['short_mv']:.2f}M (PnL: ${res['short_pnl']:+.2f}M)"
    )
    print(f"Total Gross Book:     ${res['gross_exposure']:.2f}M | Net PnL: ${res['pnl_impact']:+.2f}M")
    print(
        f"Gross IM:             ${res['gross_im']:.2f}M | Netting Credit: "
        f"-${res['netting_credit']:.2f}M ({res['applied_offset_pct']:.0f}%)"
    )
    print(
        f"Net Required IM:      ${res['net_required_im']:.2f}M | "
        f"Effective Collateral: ${res['effective_collateral']:.2f}M"
    )
    if res["margin_call"] > 0:
        print(f"MARGIN CALL:          ${res['margin_call']:.2f}M")
    else:
        print(f"Excess Margin:        ${res['excess_margin']:.2f}M")