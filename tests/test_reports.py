import copy
import datetime
import gzip
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
with patch.dict(os.environ, {key: "test" for key in (
    "ASC_ISSUER_ID", "ASC_KEY_ID", "ASC_PRIVATE_KEY", "ASC_VENDOR_NUMBER"
)}):
    import fetch_stats as stats

TEST_REPORT = ("Product Type Identifier\tUnits\tCountry Code\tDevice\tApple Identifier\tBegin Date\n"
               "1F\t2\tNO\tiPhone\t6743946348\t12/05/2026\n"
               "7F\t13\tNO\tiPhone\t6743946348\t12/05/2026\n"
               "1F\t19\tUS\tiPhone\t1234567890\t12/05/2026\n")


REFUND_ROW = "1F\t-1\tFR\tiPad\t6743946348\t12/05/2026\n"


@patch("builtins.print")
class Reports(unittest.TestCase):
    def test_retry(self, log):
        today = datetime.date(2026, 12, 12)
        existing = [{"report_date":"2026-02-25"},{"report_date":"2026-12-04"}]
        gaps = set()
        for i in range(7):
            gaps.update(stats.pending_dates(existing, today+datetime.timedelta(days=i)))
        self.assertIn("2026-03-10", gaps)
        self.assertIn("2026-12-05", gaps)
        self.assertNotIn("2026-12-04", gaps)
        all_dates = stats.pending_dates(existing, today, backfill=True)
        self.assertIn("2026-03-10", all_dates)
        self.assertNotIn("2026-12-04", all_dates)
        self.assertEqual(len(all_dates), len(set(all_dates)))
        with self.assertRaises(ValueError):
            stats.pending_dates(existing+existing, today)

    @patch.object(stats,"create_token",return_value="test")
    def test_api(self, _, log):
        session = Mock()
        response = session.get.return_value
        response.status_code = 404
        response.text = "Report is not available yet."
        self.assertIsNone(stats.fetch_report(session,"2026-12-05"))
        response.text = json.dumps({"errors": [{
            "status": "404", "code": "NOT_FOUND",
            "detail": "There were no sales for the date specified.",
        }]})
        self.assertIsNone(stats.fetch_report(session,"2026-11-14"))
        response.text = "Not found"
        for status in (401,403,404,500):
            response.status_code = status
            with self.assertRaises(RuntimeError):
                stats.fetch_report(session,"2026-12-05")
        response.status_code = 200
        response.content = gzip.compress(TEST_REPORT.encode())
        entry = stats.fetch_report(session,"2026-12-05")
        self.assertEqual(entry["total_units"],2)
        self.assertEqual(entry["sales_by_country"],{"NO":2})
        self.assertRaises(ValueError,stats.parse_report,"2026-12-06",TEST_REPORT)
        self.assertRaises(ValueError,stats.parse_report,"2026-12-05","bad")

    def test_refunds_keep_other_downloads(self, log):
        # Same-day positive and negative rows in the same country must not net out.
        mixed = (TEST_REPORT + REFUND_ROW + REFUND_ROW.replace("FR", "NO")
                 + "1F\t0\tDK\tiPad\t6743946348\t12/05/2026\n")
        entry = stats.parse_report("2026-12-05", mixed)
        self.assertEqual(entry["total_units"], 2)
        self.assertEqual(entry["sales_by_country"], {"NO": 2})
        self.assertEqual(entry["sales_by_device"], {"iPhone": 2})
        self.assertEqual(sum(entry["skipped_units_by_product_type"].values()), 13)
        self.assertTrue(any("ignored 2 negative" in str(call) for call in log.call_args_list))

    def test_refund_only_does_not_add_or_remove_downloads(self, log):
        entry = stats.parse_report("2026-12-05", TEST_REPORT.splitlines(True)[0]+REFUND_ROW)
        self.assertEqual(entry["total_units"], 0)
        self.assertEqual(entry["sales_by_country"], {})
        self.assertEqual(entry["sales_by_device"], {})
        self.assertEqual(entry["skipped_units_by_product_type"], {})

    @patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": ""})
    def test_backfill_once(self, log):
        history = json.loads((ROOT/"data/asc_history.json").read_text())
        original = copy.deepcopy(history)
        stats.recalculate(history)
        self.assertEqual(history, original)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"history.json"
            days = [{"report_date":"2026-12-03","total_units":0},
                    {"report_date":"2026-12-06","total_units":0}]
            path.write_text(json.dumps({"days":days}))
            def report(session, day):
                if day == "2026-12-05":
                    return stats.parse_report(day, TEST_REPORT + REFUND_ROW)
                if day == "2026-12-04":
                    return stats.parse_report(day, TEST_REPORT.replace("12/05/", "12/04/"))
                return None
            class Day(datetime.datetime):
                @classmethod
                def now(cls, tz=None):
                    return cls(2026,12,7,tzinfo=tz)
            with patch.object(stats,"HISTORY",str(path)), patch.object(stats,"fetch_report",report), patch.object(datetime,"datetime",Day):
                stats.main()
                first = path.read_bytes()
                stats.main()
                self.assertEqual(first,path.read_bytes())
                saved=json.loads(first)
                self.assertEqual([d["report_date"] for d in saved["days"]],
                                 ["2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06"])
                self.assertEqual(saved["total_units_all_time"],stats.BASELINE_TOTAL_UNITS_ALL_TIME+4)
                self.assertEqual(saved["last_data_update"],"2026-12-06")
