from dataclasses import  dataclass
from typing import Dict
from uuid import main

""" 
-----Fund Liquidity & Leverage Parser: 

Write a Python script to parse a publicly traded Business Development Company (BDC) 
or closed-end fund's 10-K/10-Q balance sheet,
 and compute Debt-to-Equity, asset coverage, and liquidity ratios.

"""

#create a Fund Balance-Sheet class with its fields
@dataclass
class FundBalanceSheet:
    name: str
    fund_type: str # Private Equity/Credit BDC, Hedge Fund etc
    total_assets: float
    total_debt: float
    other_liabilities: float
    nav : float # Net asset Value (Total Equity)
    unrestricted_cash: float
    undrawn_facility: float
    unfunded_commitments: float
    long_exposure: float = 0.0
    short_exposure: float = 0.0
    non_actual_assets: float = 0.0


#Create a Fund Credit Analyzer class with constructor & its own methods
class FundCreditAnalyser:

    def __init__(self, fund: FundBalanceSheet):
        self.fund = fund

        """ Calculate debt to Equity:  
        Measures total borrowed money relative to investor equity (Net Asset Value).
        
        DTE= Total debt / NAV  
        (if NAV > 0 perform operation; else set  the DTE to zero)
        """
    def debt_to_equity(self) -> float:
        return  self.fund.total_debt / self.fund.nav if self.fund.nav > 0 else 0.0

    """ 
    Asset Coverage Ratio: 
    The statutory cushion protecting lenders. 
    Under the US Investment Company Act of 1940, regulated funds and BDCs generally 
    must maintain at least 150% to 200% asset coverage..
    
    ---Asset Coverage PCT calculation:---
    #if debt is 0; return inf
        Else; 
        operation = (Total Assets - other Liabilities) 
        (NAFD = Operation / total_debt) * 100  
    """
    def asset_coverage_pct(self) -> float:
        if self.fund.total_debt == 0:
            return  float("inf")
        net_assets_for_debt = self.fund.total_assets - self.fund.other_liabilities
        return (net_assets_for_debt / self.fund.total_debt) * 100

    """ 
    Unfunded Commitment Coverage (for PE / Private Credit): 
    Measures whether a fund's available cash and undrawn credit lines 
    can cover obligations  to its portfolio companies.
    
    -- Calculate Liquidity Coverage Ratio---
    if Liquidity "use" equals to 0 return inf.
    Else, 
    Source = unrestricted_cash + undrawn_facility (LP total commitment - Capital called)
    return LCR = source / use
    """
    def liquidity_coverage_ratio(self) -> float:
        sources = self.fund.unrestricted_cash + self.fund.undrawn_facility
        uses = self.fund.unfunded_commitments
        return  sources / uses if uses > 0 else float("inf")

    """
    Gross vs. Net Leverage (for Hedge Funds): 
    Captures off-balance-sheet derivative exposure.
    
    -------Calculate Gross Leverage------ 
    GL = Exposure / NAV (if NAV > 0)
    Fallback use total Asset if no Long/Short exposure were reported.
    """
    def gross_leverage(self) -> float:
        total_exposure = self.fund.long_exposure + abs(self.fund.short_exposure)

        #Fallback to total_assets if explicit long/short books are not reported
        exposure = total_exposure if total_exposure > 0 else self.fund.total_assets
        return  exposure / self.fund.nav if self.fund.nav > 0 else 0.0

    """ Calculate NAV Drawdown to Breach:
    (Basically track the  decrease in NAV value  to alarming concerns)
    
    """
    def nav_drawdown_to_breach(self, min_coverage_pct: float = 150.0) -> float:
        """Calculates what % drop in Total Assets triggers a statutory asset coverage breach."""
        required_assets = (self.fund.total_debt * (min_coverage_pct / 100.0)
                           + self.fund.other_liabilities)
        cushion = self.fund.total_assets - required_assets
        return (
            ( cushion / self.fund.total_assets) * 100
            if self.fund.total_assets > 0
            else 0.0)

    """Generate/ Print The Risk Report """
    def generate_risk_report(self) -> Dict[str, str]:
        d_to_e = self.debt_to_equity()
        coverage= self.asset_coverage_pct()
        liq_ratio = self.liquidity_coverage_ratio()
        drawdown_buffer = self.nav_drawdown_to_breach()

        flags = []
        if d_to_e > 1.25:
            flags.append("HIGH LEVERAGE: Debt/Equity exceeds 1.25x BDC norm.")
        if coverage < 165.0:
            flags.append("TIGHT CUSHION: Asset coverage approaching 150% statutory floor.")
        if liq_ratio < 1.0:
            flags.append("LIQUIDITY DEFICIT: Available liquidity < unfunded commitments.")

        return {
            "Fund": f"{self.fund.name} ({self.fund.fund_type})",
            "Debt-to-Equity": f"{d_to_e:.2f}x",
            "Asset Coverage": f"{coverage:.1f}%",
            "Liquidity Coverage": f"{liq_ratio:.2f}x",
            "Asset Drop Before 150% Breach": f"{drawdown_buffer:.1f}%",
            "Credit Officer Alerts": " | ".join(flags) if flags else "PASS - Within Risk Appetite",
        }


""" --Create an Object of class FundBalanceSheet-- 
Example: Mock Private Credit BDC Balance Sheet ($ in millions)"""
sample_bdc = FundBalanceSheet(
    name ="Apex Middle Market Credit fund",
    fund_type="Private Equity / BDC",
    total_assets=12500.0,
    total_debt=6800.0,
    other_liabilities=300.0,
    nav=5400.0,
    unrestricted_cash=420.0,
    undrawn_facility=1100.0,
    unfunded_commitments=1650.0,
)
#----Make an Object Call for class FundCreditAnalyser -----
analyzer1 = FundCreditAnalyser(sample_bdc)
print("\n\n")
#Loop though & print the class field items' values
for metric, value in analyzer1.generate_risk_report().items():
    print(f"{metric}: {value}")

print("\n-----")
""" 
Main Street Capital Corporation
A Closed-end Non-diversify Business Development Company(BCD)
4th Quatrer Balance Sheet :


"""
mainStreet_bcd = FundBalanceSheet(
    name ="Main Street Capital Corporation",
    fund_type="Closed-end Non-diversify Business Development Company(BCD)",
    total_assets=6043538.0,
    total_debt=2835860.0,
    other_liabilities=0.0,
    nav=3207678.0,
    #---try with 0.0 value & track the difference
    unrestricted_cash=102387.0,
    undrawn_facility=18711.0,
    unfunded_commitments=0.0,
)
analyzer2 = FundCreditAnalyser(mainStreet_bcd)
print("\n\n")
for metric, value in analyzer2.generate_risk_report().items():
    print(f"{metric}: {value}")

#----------
aresCapital_bcd = FundBalanceSheet(
    name ="Ares Capital Corporation",
    fund_type="Closed-end Non-diversify / BCD",
    total_assets=30596.0,
    total_debt=16650.0,
    other_liabilities=0.0,
    nav=30596.0,
    #---try with 0.0 value & track the difference
    unrestricted_cash=0.0,
    undrawn_facility=0.0,
    unfunded_commitments=0.0,
)
analyzer3 = FundCreditAnalyser(aresCapital_bcd)
print("\n\n")
for metric, value in analyzer3.generate_risk_report().items():
    print(f"{metric}: {value}")


if __name__ == '__main__':
    main()
