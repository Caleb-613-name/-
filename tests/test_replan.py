from __future__ import annotations

import unittest
from copy import deepcopy

from replan import ReplanError, replan_schedule
from validator import as_datetime, validate_schedule
from tests.demo_data import cloned_schedule, find_row, make_data


BASELINE = "2026-12-17T07:00:00"


class UrgentOrderTests(unittest.TestCase):
    def setUp(self):
        self.data = make_data()
        self.schedule = cloned_schedule()
        self.event = {
            "type": "urgent_order",
            "order": {
                "order_id": "U1",
                "product_id": "P1",
                "quantity": 1,
                "priority": 10,
                "due_date": "2026-12-18T18:00:00",
            },
        }

    def test_urgent_order_is_inserted_and_schedule_is_valid(self):
        result = replan_schedule(
            self.schedule,
            self.event,
            self.data,
            {"replan_time": BASELINE, "version": "urgent_v2"},
        )
        self.assertTrue(result.success, [i["message"] for i in result.issues.errors])
        urgent_rows = [row for row in result if row["order_id"] == "U1"]
        self.assertEqual({row["operation_id"] for row in urgent_rows}, {"OP10", "OP20"})
        self.assertTrue(all(row["version"] == "urgent_v2" for row in result))
        self.assertTrue(all(row["start_time"] for row in urgent_rows))
        self.assertEqual(result.unassigned, [])

    def test_started_task_is_unchanged(self):
        baseline = "2026-12-17T08:30:00"
        before = deepcopy(find_row(self.schedule, "O1", "OP10"))
        result = replan_schedule(self.schedule, self.event, self.data, {"replan_time": baseline})
        after = find_row(result, "O1", "OP10")
        self.assertEqual(after["start_time"], before["start_time"])
        self.assertEqual(after["end_time"], before["end_time"])
        self.assertEqual(after["machine_id"], before["machine_id"])
        self.assertEqual(after["worker_id"], before["worker_id"])
        self.assertTrue(result.success, [i["message"] for i in result.issues.errors])

    def test_input_schedule_is_not_mutated(self):
        original = deepcopy(self.schedule)
        replan_schedule(self.schedule, self.event, self.data, {"replan_time": BASELINE})
        self.assertEqual(self.schedule, original)

    def test_duplicate_urgent_order_is_rejected(self):
        self.event["order"]["order_id"] = "O1"
        with self.assertRaises(ReplanError):
            replan_schedule(self.schedule, self.event, self.data, {"replan_time": BASELINE})

    def test_missing_route_is_rejected(self):
        self.event["order"]["product_id"] = "UNKNOWN"
        with self.assertRaises(ReplanError):
            replan_schedule(self.schedule, self.event, self.data, {"replan_time": BASELINE})


class MachineFailureTests(unittest.TestCase):
    def setUp(self):
        self.data = make_data()
        self.schedule = cloned_schedule()
        self.event = {
            "type": "machine_failure",
            "machine_id": "M10",
            "start_time": "2026-12-17T08:30:00",
            "end_time": "2026-12-17T12:00:00",
            "reason": "主轴故障",
        }

    def test_alternative_machine_is_used_and_unaffected_order_is_stable(self):
        result = replan_schedule(self.schedule, self.event, self.data, {"replan_time": BASELINE})
        self.assertTrue(result.success, [i["message"] for i in result.issues.errors])
        affected = find_row(result, "O1", "OP10")
        self.assertNotEqual(affected["machine_id"], "M10")
        self.assertEqual(affected["machine_id"], "M11")

        # O2 不受 M10 故障影响，时间和资源保持不变。
        for operation_id in ("OP10", "OP20"):
            before = find_row(self.schedule, "O2", operation_id)
            after = find_row(result, "O2", operation_id)
            self.assertEqual(after["start_time"], before["start_time"])
            self.assertEqual(after["end_time"], before["end_time"])
            self.assertEqual(after["machine_id"], before["machine_id"])
            self.assertEqual(after["worker_id"], before["worker_id"])

        downtime = [
            {
                "machine_id": "M10",
                "start_time": self.event["start_time"],
                "end_time": self.event["end_time"],
            }
        ]
        check = validate_schedule(result, self.data, downtime)
        self.assertTrue(check.ok, [i["message"] for i in check.errors])
        self.assertTrue(any(change["order_id"] == "O1" for change in result.changes))

    def test_same_machine_used_after_failure_when_no_alternative(self):
        data = make_data(alternative_machine=False)
        # O2 改到 M10 下午，形成额外占用，验证重排会继续寻找更晚空档。
        o2_op10 = find_row(self.schedule, "O2", "OP10")
        o2_op10["machine_id"] = "M10"
        o2_op10["worker_id"] = "W3"

        result = replan_schedule(self.schedule, self.event, data, {"replan_time": BASELINE})
        self.assertTrue(result.success, [i["message"] for i in result.issues.errors])
        affected = find_row(result, "O1", "OP10")
        self.assertEqual(affected["machine_id"], "M10")
        self.assertGreaterEqual(as_datetime(affected["start_time"]), as_datetime(self.event["end_time"]))
        check = validate_schedule(result, data, [self.event])
        self.assertTrue(check.ok, [i["message"] for i in check.errors])

    def test_invalid_failure_interval_is_rejected(self):
        self.event["end_time"] = "2026-12-17T08:00:00"
        with self.assertRaises(ReplanError):
            replan_schedule(self.schedule, self.event, self.data, {"replan_time": BASELINE})


if __name__ == "__main__":
    unittest.main()
