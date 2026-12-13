"""不依赖企业原始表的小型脱敏测试数据。"""

from __future__ import annotations

from copy import deepcopy


def make_data(*, alternative_machine: bool = True) -> dict:
    machines = [
        {"machine_id": "M10", "machine_group": "turning", "available_start": "2026-12-17T08:00:00"},
        {"machine_id": "M20", "machine_group": "milling", "available_start": "2026-12-17T08:00:00"},
    ]
    if alternative_machine:
        machines.insert(
            1,
            {"machine_id": "M11", "machine_group": "turning", "available_start": "2026-12-17T08:00:00"},
        )

    return {
        "orders": [
            {"order_id": "O1", "product_id": "P1", "quantity": 10, "priority": 1, "due_date": "2026-12-20T18:00:00"},
            {"order_id": "O2", "product_id": "P2", "quantity": 5, "priority": 1, "due_date": "2026-12-20T18:00:00"},
        ],
        "operations": [
            {
                "product_id": "P1",
                "operation_id": "OP10",
                "sequence": 10,
                "machine_group": "turning",
                "setup_hours": 1,
                "hours_per_unit": 0.1,
                "required_skill": "turning",
            },
            {
                "product_id": "P1",
                "operation_id": "OP20",
                "sequence": 20,
                "machine_group": "milling",
                "setup_hours": 0.5,
                "hours_per_unit": 0.2,
                "required_skill": "milling",
            },
            {
                "product_id": "P2",
                "operation_id": "OP10",
                "sequence": 10,
                "machine_group": "turning",
                "setup_hours": 0.5,
                "hours_per_unit": 0.1,
                "required_skill": "turning",
            },
            {
                "product_id": "P2",
                "operation_id": "OP20",
                "sequence": 20,
                "machine_group": "milling",
                "setup_hours": 0.5,
                "hours_per_unit": 0.1,
                "required_skill": "milling",
            },
        ],
        "machines": machines,
        "workers": [
            {"worker_id": "W1", "worker_name": "W1", "available_start": "2026-12-17T08:00:00"},
            {"worker_id": "W2", "worker_name": "W2", "available_start": "2026-12-17T08:00:00"},
            {"worker_id": "W3", "worker_name": "W3", "available_start": "2026-12-17T08:00:00"},
        ],
        "skills": [
            {"worker_id": "W1", "operation_id": "OP10", "skill_level": 3},
            {"worker_id": "W3", "operation_id": "OP10", "skill_level": 3},
            {"worker_id": "W2", "operation_id": "OP20", "skill_level": 3},
            {"worker_id": "W1", "skill": "turning", "skill_level": 3},
            {"worker_id": "W3", "skill": "turning", "skill_level": 3},
            {"worker_id": "W2", "skill": "milling", "skill_level": 3},
        ],
    }


def make_schedule() -> list[dict]:
    return [
        {
            "order_id": "O1",
            "operation_id": "OP10",
            "sequence": 10,
            "machine_id": "M10",
            "worker_id": "W1",
            "start_time": "2026-12-17T08:00:00",
            "end_time": "2026-12-17T10:00:00",
            "due_date": "2026-12-20T18:00:00",
            "delay_hours": 0,
            "status": "未开始",
            "version": "v1",
            "note": "",
        },
        {
            "order_id": "O1",
            "operation_id": "OP20",
            "sequence": 20,
            "machine_id": "M20",
            "worker_id": "W2",
            "start_time": "2026-12-17T10:30:00",
            "end_time": "2026-12-17T12:00:00",
            "due_date": "2026-12-20T18:00:00",
            "delay_hours": 0,
            "status": "未开始",
            "version": "v1",
            "note": "",
        },
        {
            "order_id": "O2",
            "operation_id": "OP10",
            "sequence": 10,
            "machine_id": "M11",
            "worker_id": "W3",
            "start_time": "2026-12-17T13:00:00",
            "end_time": "2026-12-17T15:00:00",
            "due_date": "2026-12-20T18:00:00",
            "delay_hours": 0,
            "status": "未开始",
            "version": "v1",
            "note": "",
        },
        {
            "order_id": "O2",
            "operation_id": "OP20",
            "sequence": 20,
            "machine_id": "M20",
            "worker_id": "W2",
            "start_time": "2026-12-17T15:30:00",
            "end_time": "2026-12-17T17:00:00",
            "due_date": "2026-12-20T18:00:00",
            "delay_hours": 0,
            "status": "未开始",
            "version": "v1",
            "note": "",
        },
    ]


def cloned_schedule() -> list[dict]:
    return deepcopy(make_schedule())


def find_row(schedule: list[dict], order_id: str, operation_id: str) -> dict:
    return next(
        row
        for row in schedule
        if row["order_id"] == order_id and row["operation_id"] == operation_id
    )
