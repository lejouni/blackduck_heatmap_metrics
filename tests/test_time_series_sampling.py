import unittest

import pandas as pd

from blackduck_metrics.analyzer import generate_chart_data


class TimeSeriesSamplingTests(unittest.TestCase):
    def test_status_series_share_hours_and_retain_sampled_failed_peak(self):
        hours = pd.date_range("2026-01-01", periods=240, freq="h")
        rows = [
            {
                "hour": hour.isoformat(),
                "state": "COMPLETED",
                "scanCount": 2,
                "totalScanSize": 10,
            }
            for hour in hours
        ]
        rows.extend(
            {
                "hour": hour.isoformat(),
                "state": "FAILED",
                "scanCount": 1,
                "totalScanSize": 1000 if index == 0 else 1,
            }
            for index, hour in enumerate(hours[1::2])
        )
        charts = generate_chart_data({"data.csv": pd.DataFrame(rows)})

        for series in (charts, charts["time_series_by_year"]["2026"]):
            with self.subTest(scope="year" if series is not charts else "all"):
                all_traces = series["time_series"]
                failed_traces = series["time_series_failed"]
                success_traces = series["time_series_success"]
                for all_trace, failed, success in zip(all_traces, failed_traces, success_traces):
                    self.assertEqual(all_trace["x"], failed["x"])
                    self.assertEqual(all_trace["x"], success["x"])
                    self.assertTrue(all(a >= b for a, b in zip(all_trace["y"], failed["y"])))
                    self.assertIn(0, failed["y"])
                self.assertEqual(max(failed_traces[1]["y"]), 1000)
                self.assertGreaterEqual(max(all_traces[1]["y"]), 1000)

    def test_rows_without_state_or_scan_count_keep_hourly_row_counts(self):
        data = pd.DataFrame({"hour": ["2026-01-01 01:00:00"] * 2})
        charts = generate_chart_data({"data.csv": data})
        series = charts["time_series_by_year"]["2026"]
        self.assertEqual(series["time_series"][0]["y"], [2])
        self.assertEqual(series["time_series_failed"][0]["y"], [2])


if __name__ == "__main__":
    unittest.main()
