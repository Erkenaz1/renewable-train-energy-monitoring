import unittest

from renewable_train_monitoring.app.data import ARCHITECTURE, SCENARIOS, STATIONS
from renewable_train_monitoring.app.ems import make_decision
from renewable_train_monitoring.app.forecasting import build_forecast
from renewable_train_monitoring.app.quality import build_forecast_quality_report


class MonitoringCalculationsTests(unittest.TestCase):
    def test_forecast_builds_full_day_and_consistent_energy_totals(self) -> None:
        forecast = build_forecast(STATIONS["turkestan"], SCENARIOS["base"])
        totals = forecast["totals"]

        self.assertEqual(len(forecast["series"]), 24)
        self.assertAlmostEqual(
            totals["res_mwh"], totals["pv_mwh"] + totals["wind_mwh"], places=2
        )
        self.assertGreaterEqual(totals["min_bess_soc_pct"], 15)
        self.assertLessEqual(totals["final_bess_soc_pct"], 98)

    def test_high_speed_scenario_requests_forced_charge(self) -> None:
        station = STATIONS["turkestan"]
        scenario = SCENARIOS["high_speed"]
        decision = make_decision(station, scenario, build_forecast(station, scenario))

        self.assertEqual(decision["risk"], "red")
        self.assertIn("зарядка", decision["title"].lower())
        self.assertTrue(decision["decision_support_explain"])

    def test_validation_report_passes_all_calculation_checks(self) -> None:
        report = build_forecast_quality_report()

        self.assertEqual(report["summary"]["warnings"], [])
        self.assertEqual(
            report["summary"]["checks_passed"], report["summary"]["checks_total"]
        )

    def test_architecture_does_not_claim_machine_learning(self) -> None:
        description = " ".join(str(item) for item in ARCHITECTURE)

        self.assertNotIn("AI/ML", description)


if __name__ == "__main__":
    unittest.main()

