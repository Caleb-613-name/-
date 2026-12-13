"""运行普通排产校验、紧急插单、设备故障三个演示场景并保存结果。

仅使用 tests/demo_data.py 中的虚拟数据，不读取企业原始表。
输出到 output/，该目录已被 .gitignore 忽略。
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from replan import replan_schedule  # noqa: E402
from validator import validate_schedule  # noqa: E402
from tests.demo_data import cloned_schedule, make_data  # noqa: E402

OUTPUT = ROOT / "output"
FIELDS = [
    "order_id",
    "operation_id",
    "sequence",
    "machine_id",
    "worker_id",
    "start_time",
    "end_time",
    "due_date",
    "delay_hours",
    "status",
    "version",
    "note",
]


def save_json(name: str, payload: dict) -> None:
    path = OUTPUT / name
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"JSON: {path}")


def save_schedule_csv(name: str, schedule: list[dict]) -> None:
    path = OUTPUT / name
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in schedule:
            writer.writerow(row)
    print(f"CSV:  {path}")


def main() -> int:
    OUTPUT.mkdir(exist_ok=True)
    data = make_data()
    original = cloned_schedule()

    initial = validate_schedule(original, data)
    save_json("01_initial_validation.json", initial.to_dict())
    save_schedule_csv("01_initial_schedule.csv", original)
    print(f"普通排产: ok={initial.ok}, errors={len(initial.errors)}, warnings={len(initial.warnings)}")

    urgent = replan_schedule(
        original,
        {
            "type": "urgent_order",
            "order": {
                "order_id": "U1",
                "product_id": "P1",
                "quantity": 1,
                "priority": 10,
                "due_date": "2026-12-18T18:00:00",
            },
        },
        data,
        {"replan_time": "2026-12-17T07:00:00", "version": "urgent_v2"},
    )
    save_json("02_urgent_result.json", urgent.to_dict())
    save_schedule_csv("02_urgent_schedule.csv", urgent)
    print(f"紧急插单: success={urgent.success}, rows={len(urgent)}, changes={len(urgent.changes)}")

    failure = replan_schedule(
        original,
        {
            "type": "machine_failure",
            "machine_id": "M10",
            "start_time": "2026-12-17T08:30:00",
            "end_time": "2026-12-17T12:00:00",
            "reason": "主轴故障",
        },
        data,
        {"replan_time": "2026-12-17T07:00:00", "version": "failure_v2"},
    )
    save_json("03_failure_result.json", failure.to_dict())
    save_schedule_csv("03_failure_schedule.csv", failure)
    print(f"设备故障: success={failure.success}, rows={len(failure)}, changes={len(failure.changes)}")

    return 0 if initial.ok and urgent.success and failure.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
