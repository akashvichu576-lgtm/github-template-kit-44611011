import io
import unittest
from pathlib import Path

import pandas as pd

from analysis_core import analyze, mask, messages, parse_reply, report, select_records, summarize


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.df = pd.read_csv("data/server_logs.csv")

    def run_data(self):
        return analyze(io.StringIO(self.df.to_csv(index=False)))

    def test_sample(self):
        df, timeline, groups, masked = self.run_data()
        self.assertEqual(len(df), 360)
        self.assertEqual(timeline.errors.sum(), groups.events.sum())
        self.assertTrue(timeline.spike.any())
        self.assertGreater(masked, 0)

    def test_no_errors(self):
        self.df["level"] = "INFO"
        self.assertTrue(self.run_data()[2].empty)

    def test_empty(self):
        self.df = self.df.iloc[:0]
        with self.assertRaisesRegex(ValueError, "no records"):
            self.run_data()

    def test_missing(self):
        del self.df["service"]
        with self.assertRaisesRegex(ValueError, "service"):
            self.run_data()

    def test_bad_time(self):
        self.df.loc[0, "timestamp"] = "yesterday"
        with self.assertRaises(ValueError):
            self.run_data()

    def test_negative_latency(self):
        self.df.loc[0, "response_ms"] = -1
        with self.assertRaises(ValueError):
            self.run_data()

    def test_fake_key(self):
        self.assertEqual(mask("api_key=fake123"), ("[SECRET]", 1))

    def test_addresses(self):
        self.assertEqual(mask("192.0.2.1 ::1 a@example.test"), ("[IP] [IP] [EMAIL]", 3))

    def test_grouping(self):
        self.df = self.df.iloc[:2].copy()
        self.df["level"] = "ERROR"
        self.df["service"] = "auth"
        self.df["message"] = ["Timeout 41", "Timeout 42"]
        self.assertEqual(self.run_data()[2].events.tolist(), [2])

    def test_filter_time_service_and_search(self):
        df, _, _, _ = self.run_data()
        start = df.timestamp.min().tz_localize(None)
        end = start + pd.Timedelta(minutes=15)
        selected = select_records(df, start, end, ["auth"], "REJECTED")
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected.iloc[0].service, "auth")

    def test_filter_response_time_and_status_code_ranges(self):
        timestamps = pd.to_datetime(
            [
                "2026-01-01 00:00:00+00:00",
                "2026-01-01 00:01:00+00:00",
                "2026-01-01 00:02:00+00:00",
                "2026-01-01 00:03:00+00:00",
            ],
            utc=True,
        )
        records = pd.DataFrame({
            "timestamp": timestamps,
            "service": "payments",
            "level": "ERROR",
            "status_code": [404, 500, 404, 503],
            "response_ms": [20, 30, 15, 25],
            "message": "Timeout",
        })
        selected = select_records(
            records,
            timestamps[0],
            timestamps[-1],
            ["payments"],
            response_ms_range=(20, 30),
            status_code_range=(404, 500),
        )
        self.assertEqual(selected.response_ms.tolist(), [20, 30])
        self.assertEqual(selected.status_code.tolist(), [404, 500])

    def test_filtered_timeline_uses_previous_window_history(self):
        timestamps = pd.to_datetime(
            ["2026-01-01 00:15:00+00:00"] * 6 + ["2026-01-01 00:30:00+00:00"] * 5,
            utc=True,
        )
        records = pd.DataFrame({
            "timestamp": timestamps,
            "service": "payments",
            "level": "ERROR",
            "status_code": 503,
            "response_ms": 100,
            "message": "Timeout",
            "window": timestamps.floor("15min"),
            "error": True,
        })
        history = records[records.window < pd.Timestamp("2026-01-01 00:30:00+00:00")]
        selected = records[records.window == pd.Timestamp("2026-01-01 00:30:00+00:00")]
        timeline, _ = summarize(selected, history)
        row = timeline.iloc[0]
        self.assertEqual(row.errors, 5)
        self.assertEqual(row.previous, 6)
        self.assertFalse(row.spike)

    def test_cap(self):
        groups = pd.DataFrame({"sample": [f"example-{i}" for i in range(45)]})
        self.assertEqual(len(messages(groups)), 20)

    def test_invalid_ai(self):
        for raw in ["", "[]", "{}", '{"summary":42}']:
            with self.assertRaises(ValueError):
                parse_reply(raw)

    def test_template(self):
        result = parse_reply('{"summary":"Timeout","hypothesis":"Possible congestion","check":"Inspect queues"}')
        self.assertIn("## Observed impact", report(self.run_data()[2], result))

    def test_prompt_revision(self):
        for v, expected in [("v1", False), ("v2", True)]:
            prompt = Path(f"prompts/{v}.txt").read_text()
            self.assertEqual("unverified hypothesis" in prompt, expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
