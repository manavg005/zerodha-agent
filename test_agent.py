"""Unit tests for agent.py portfolio functions.

All kite API calls are mocked — no credentials or network required.
"""
import json
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

# Set dummy env vars before importing agent so KiteConnect doesn't raise
os.environ.setdefault("KITE_API_KEY", "test_api_key")
os.environ.setdefault("KITE_ACCESS_TOKEN", "test_access_token")

# Patch kite at the module level before import
with patch("kiteconnect.KiteConnect") as _mock_kite_cls:
    _mock_kite_cls.return_value = MagicMock()
    import agent


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

EQUITY_HOLDINGS = [
    {
        "tradingsymbol": "RELIANCE",
        "quantity": 10,
        "average_price": 2000.0,
        "last_price": 2200.0,
        "pnl": 2000.0,
        "day_change_percentage": 1.5,
        "day_change": 30.0,
    },
    {
        "tradingsymbol": "TCS",
        "quantity": 5,
        "average_price": 3500.0,
        "last_price": 3300.0,
        "pnl": -1000.0,
        "day_change_percentage": -2.0,
        "day_change": -70.0,
    },
    {
        "tradingsymbol": "INFY",
        "quantity": 20,
        "average_price": 1500.0,
        "last_price": 1600.0,
        "pnl": 2000.0,
        "day_change_percentage": 3.5,
        "day_change": 54.0,
    },
]

MF_HOLDINGS = [
    {
        "fund": "SBI BlueChip Fund",
        "folio": "123456",
        "quantity": 100.0,
        "average_price": 50.0,
        "last_price": 60.0,
    },
    {
        "fund": "Axis Long Term Equity",
        "folio": "789012",
        "quantity": 200.0,
        "average_price": 80.0,
        "last_price": 75.0,
    },
]

MF_SIPS = [
    {
        "fund": "SBI BlueChip Fund",
        "tradingsymbol": "SBI123",
        "sip_id": "SIP001",
        "status": "active",
        "instalment_amount": 5000,
        "frequency": "monthly",
        "next_instalment": "2026-05-01",
        "pending_instalments": 24,
        "completed_instalments": 12,
    },
    {
        "fund": "Axis Long Term Equity",
        "tradingsymbol": "AXIS456",
        "sip_id": "SIP002",
        "status": "paused",  # inactive — should be excluded
        "instalment_amount": 3000,
        "frequency": "monthly",
        "next_instalment": "",
        "pending_instalments": 0,
        "completed_instalments": 6,
    },
]


# ---------------------------------------------------------------------------
# Tests: get_holdings
# ---------------------------------------------------------------------------

class TestGetHoldings(unittest.TestCase):
    def setUp(self):
        agent.kite.holdings.return_value = EQUITY_HOLDINGS

    def test_returns_json_list(self):
        result = json.loads(agent.get_holdings())
        self.assertIsInstance(result, list)
        self.assertEqual(len(result), 3)

    def test_symbol_present(self):
        result = json.loads(agent.get_holdings())
        symbols = [h["symbol"] for h in result]
        self.assertIn("RELIANCE", symbols)
        self.assertIn("TCS", symbols)

    def test_pnl_percent_calculated_correctly(self):
        result = json.loads(agent.get_holdings())
        reliance = next(h for h in result if h["symbol"] == "RELIANCE")
        # (2200 - 2000) / 2000 * 100 = 10.0
        self.assertAlmostEqual(reliance["pnl_percent"], 10.0)

    def test_current_value_calculated_correctly(self):
        result = json.loads(agent.get_holdings())
        reliance = next(h for h in result if h["symbol"] == "RELIANCE")
        self.assertAlmostEqual(reliance["current_value"], 22000.0)

    def test_negative_pnl_percent(self):
        result = json.loads(agent.get_holdings())
        tcs = next(h for h in result if h["symbol"] == "TCS")
        # (3300 - 3500) / 3500 * 100 ≈ -5.71
        self.assertLess(tcs["pnl_percent"], 0)

    def test_zero_avg_price_does_not_crash(self):
        agent.kite.holdings.return_value = [
            {**EQUITY_HOLDINGS[0], "average_price": 0, "pnl": 0}
        ]
        result = json.loads(agent.get_holdings())
        self.assertEqual(result[0]["pnl_percent"], 0)

    def test_empty_holdings(self):
        agent.kite.holdings.return_value = []
        result = json.loads(agent.get_holdings())
        self.assertEqual(result, [])


# ---------------------------------------------------------------------------
# Tests: get_portfolio_summary
# ---------------------------------------------------------------------------

class TestGetPortfolioSummary(unittest.TestCase):
    def setUp(self):
        agent.kite.holdings.return_value = EQUITY_HOLDINGS

    def test_asset_type_is_equity(self):
        result = json.loads(agent.get_portfolio_summary())
        self.assertEqual(result["asset_type"], "equity")

    def test_total_invested(self):
        # 10*2000 + 5*3500 + 20*1500 = 20000 + 17500 + 30000 = 67500
        result = json.loads(agent.get_portfolio_summary())
        self.assertAlmostEqual(result["total_invested"], 67500.0)

    def test_current_value(self):
        # 10*2200 + 5*3300 + 20*1600 = 22000 + 16500 + 32000 = 70500
        result = json.loads(agent.get_portfolio_summary())
        self.assertAlmostEqual(result["current_value"], 70500.0)

    def test_total_pnl(self):
        result = json.loads(agent.get_portfolio_summary())
        self.assertAlmostEqual(result["total_pnl"], 70500.0 - 67500.0)

    def test_num_holdings(self):
        result = json.loads(agent.get_portfolio_summary())
        self.assertEqual(result["num_holdings"], 3)

    def test_today_change_rupees(self):
        # 10*30 + 5*(-70) + 20*54 = 300 - 350 + 1080 = 1030
        result = json.loads(agent.get_portfolio_summary())
        self.assertAlmostEqual(result["today_change_rupees"], 1030.0)

    def test_empty_holdings_does_not_crash(self):
        agent.kite.holdings.return_value = []
        result = json.loads(agent.get_portfolio_summary())
        self.assertEqual(result["total_invested"], 0)
        self.assertEqual(result["total_pnl_percent"], 0)


# ---------------------------------------------------------------------------
# Tests: get_top_movers
# ---------------------------------------------------------------------------

class TestGetTopMovers(unittest.TestCase):
    def setUp(self):
        agent.kite.holdings.return_value = EQUITY_HOLDINGS

    def test_both_returns_gainers_and_losers(self):
        result = json.loads(agent.get_top_movers("both"))
        self.assertIn("top_gainers", result)
        self.assertIn("top_losers", result)

    def test_gainers_only(self):
        result = json.loads(agent.get_top_movers("gainers"))
        self.assertIn("top_gainers", result)
        self.assertNotIn("top_losers", result)

    def test_losers_only(self):
        result = json.loads(agent.get_top_movers("losers"))
        self.assertIn("top_losers", result)
        self.assertNotIn("top_gainers", result)

    def test_gainers_are_positive(self):
        result = json.loads(agent.get_top_movers("gainers"))
        for g in result["top_gainers"]:
            self.assertGreater(g["change_percent"], 0)

    def test_losers_are_negative(self):
        result = json.loads(agent.get_top_movers("losers"))
        for lo in result["top_losers"]:
            self.assertLess(lo["change_percent"], 0)

    def test_default_direction_is_both(self):
        result = json.loads(agent.get_top_movers())
        self.assertIn("top_gainers", result)
        self.assertIn("top_losers", result)

    def test_at_most_three_gainers(self):
        result = json.loads(agent.get_top_movers("gainers"))
        self.assertLessEqual(len(result["top_gainers"]), 3)

    def test_all_losers_no_gainers(self):
        agent.kite.holdings.return_value = [
            {**h, "day_change_percentage": -abs(h["day_change_percentage"])}
            for h in EQUITY_HOLDINGS
        ]
        result = json.loads(agent.get_top_movers("gainers"))
        self.assertEqual(result["top_gainers"], [])


# ---------------------------------------------------------------------------
# Tests: get_mf_holdings
# ---------------------------------------------------------------------------

class TestGetMfHoldings(unittest.TestCase):
    def setUp(self):
        agent.kite.mf_holdings.return_value = MF_HOLDINGS

    def test_returns_json_list(self):
        result = json.loads(agent.get_mf_holdings())
        self.assertEqual(len(result), 2)

    def test_scheme_names_present(self):
        result = json.loads(agent.get_mf_holdings())
        names = [h["scheme_name"] for h in result]
        self.assertIn("SBI BlueChip Fund", names)

    def test_pnl_positive_for_appreciated_fund(self):
        result = json.loads(agent.get_mf_holdings())
        sbi = next(h for h in result if "SBI" in h["scheme_name"])
        # 100 units, avg 50, current 60 → pnl = 1000
        self.assertAlmostEqual(sbi["pnl"], 1000.0)

    def test_pnl_negative_for_declined_fund(self):
        result = json.loads(agent.get_mf_holdings())
        axis = next(h for h in result if "Axis" in h["scheme_name"])
        # 200 units, avg 80, current 75 → pnl = -1000
        self.assertAlmostEqual(axis["pnl"], -1000.0)

    def test_invested_value_correct(self):
        result = json.loads(agent.get_mf_holdings())
        sbi = next(h for h in result if "SBI" in h["scheme_name"])
        self.assertAlmostEqual(sbi["invested_value"], 5000.0)

    def test_empty_holdings(self):
        agent.kite.mf_holdings.return_value = []
        result = json.loads(agent.get_mf_holdings())
        self.assertEqual(result, [])

    def test_missing_fund_field_falls_back_to_tradingsymbol(self):
        agent.kite.mf_holdings.return_value = [
            {"tradingsymbol": "FALLBACK123", "quantity": 10, "average_price": 100, "last_price": 110}
        ]
        result = json.loads(agent.get_mf_holdings())
        self.assertEqual(result[0]["scheme_name"], "FALLBACK123")


# ---------------------------------------------------------------------------
# Tests: get_mf_summary
# ---------------------------------------------------------------------------

class TestGetMfSummary(unittest.TestCase):
    def setUp(self):
        agent.kite.mf_holdings.return_value = MF_HOLDINGS

    def test_asset_type_is_mutual_funds(self):
        result = json.loads(agent.get_mf_summary())
        self.assertEqual(result["asset_type"], "mutual_funds")

    def test_total_invested(self):
        # SBI: 100*50=5000, Axis: 200*80=16000 → total 21000
        result = json.loads(agent.get_mf_summary())
        self.assertAlmostEqual(result["total_invested"], 21000.0)

    def test_current_value(self):
        # SBI: 100*60=6000, Axis: 200*75=15000 → total 21000
        result = json.loads(agent.get_mf_summary())
        self.assertAlmostEqual(result["current_value"], 21000.0)

    def test_num_schemes(self):
        result = json.loads(agent.get_mf_summary())
        self.assertEqual(result["num_schemes"], 2)

    def test_by_fund_house_keys(self):
        result = json.loads(agent.get_mf_summary())
        fund_houses = list(result["by_fund_house"].keys())
        self.assertIn("SBI", fund_houses)
        self.assertIn("Axis", fund_houses)

    def test_fund_house_pnl(self):
        result = json.loads(agent.get_mf_summary())
        sbi = result["by_fund_house"]["SBI"]
        self.assertAlmostEqual(sbi["pnl"], 1000.0)  # 6000 - 5000

    def test_empty_holdings(self):
        agent.kite.mf_holdings.return_value = []
        result = json.loads(agent.get_mf_summary())
        self.assertEqual(result["total_pnl_percent"], 0)
        self.assertEqual(result["by_fund_house"], {})


# ---------------------------------------------------------------------------
# Tests: get_mf_sips
# ---------------------------------------------------------------------------

class TestGetMfSips(unittest.TestCase):
    def setUp(self):
        agent.kite.mf_sips.return_value = MF_SIPS

    def test_only_active_sips_returned(self):
        result = json.loads(agent.get_mf_sips())
        self.assertEqual(result["total_active"], 1)

    def test_monthly_outflow_calculated(self):
        result = json.loads(agent.get_mf_sips())
        self.assertEqual(result["monthly_outflow"], 5000)

    def test_sip_fields_present(self):
        result = json.loads(agent.get_mf_sips())
        sip = result["active_sips"][0]
        required_fields = ["scheme_name", "sip_id", "instalment_amount", "frequency", "next_instalment"]
        for field in required_fields:
            self.assertIn(field, sip)

    def test_no_active_sips(self):
        agent.kite.mf_sips.return_value = [
            {**MF_SIPS[0], "status": "cancelled"},
            {**MF_SIPS[1], "status": "paused"},
        ]
        result = json.loads(agent.get_mf_sips())
        self.assertEqual(result["total_active"], 0)
        self.assertEqual(result["monthly_outflow"], 0)

    def test_empty_sip_list(self):
        agent.kite.mf_sips.return_value = []
        result = json.loads(agent.get_mf_sips())
        self.assertEqual(result["total_active"], 0)


# ---------------------------------------------------------------------------
# Tests: get_combined_summary
# ---------------------------------------------------------------------------

class TestGetCombinedSummary(unittest.TestCase):
    def setUp(self):
        agent.kite.holdings.return_value = EQUITY_HOLDINGS
        agent.kite.mf_holdings.return_value = MF_HOLDINGS

    def test_combined_total_invested(self):
        # equity: 67500, mf: 21000
        result = json.loads(agent.get_combined_summary())
        self.assertAlmostEqual(result["total_invested"], 88500.0)

    def test_combined_current_value(self):
        # equity: 70500, mf: 21000
        result = json.loads(agent.get_combined_summary())
        self.assertAlmostEqual(result["total_current_value"], 91500.0)

    def test_allocation_sums_to_100(self):
        result = json.loads(agent.get_combined_summary())
        alloc = result["asset_allocation"]
        total = alloc["equity"]["allocation_percent"] + alloc["mutual_funds"]["allocation_percent"]
        self.assertAlmostEqual(total, 100.0, places=1)

    def test_equity_num_stocks(self):
        result = json.loads(agent.get_combined_summary())
        self.assertEqual(result["asset_allocation"]["equity"]["num_stocks"], 3)

    def test_mf_num_schemes(self):
        result = json.loads(agent.get_combined_summary())
        self.assertEqual(result["asset_allocation"]["mutual_funds"]["num_schemes"], 2)

    def test_empty_both(self):
        agent.kite.holdings.return_value = []
        agent.kite.mf_holdings.return_value = []
        result = json.loads(agent.get_combined_summary())
        self.assertEqual(result["total_invested"], 0)
        self.assertEqual(result["total_pnl_percent"], 0)

    def test_pnl_sign(self):
        result = json.loads(agent.get_combined_summary())
        # current > invested so pnl > 0
        self.assertGreater(result["total_pnl"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
