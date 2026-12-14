# 一木乐业智能排产软件

对应榜单 **WJ-2026-04：精密加工 AI 智能排产与进度管控系统**。

当前仓库处于开发初期。本分支完成何负责的排产校验、紧急插单、设备故障重排和独立测试；刘的初始排产算法、谷的 Streamlit 页面尚未提交。

## 当前已实现

### `validator.py`

```python
validate_schedule(schedule, data=None, calendars=None)
```

支持 `list[dict]` 和 `pandas.DataFrame`，返回 `ValidationReport`（问题列表），可使用：

- `report.ok`：是否不存在硬冲突；
- `report.errors`：错误列表；
- `report.warnings`：警告列表；
- `report.to_dict()`：汇总及全部问题。

检查项包括：

- 订单号、工序号缺失和工序重复；
- 工艺路线漏排；
- 工序先后顺序；
- 设备时间重叠；
- 人员时间重叠；
- 人员技能和等级；
- 设备加工类别；
- 设备停机、故障和维修区间；
- 非法时间、未安排原因；
- 订单延期和交期缺失。

### `replan.py`

```python
replan_schedule(current_schedule, event, data=None, params=None)
```

支持两类事件：

```python
{
    "type": "urgent_order",
    "order": {
        "order_id": "U1",
        "product_id": "P1",
        "quantity": 1,
        "due_date": "2026-12-18T18:00:00",
    },
}
```

```python
{
    "type": "machine_failure",
    "machine_id": "M10",
    "start_time": "2026-12-17T08:30:00",
    "end_time": "2026-12-17T12:00:00",
    "reason": "主轴故障",
}
```

`params` 可传：

- `replan_time` / `baseline_time`：重排基准时间；
- `version`：新计划版本；
- `allow_earlier_than_original`：是否允许普通任务早于原计划，默认 `False`；
- `place_task`：注入刘的设备、人员和空档查询适配器。

返回 `ReplanResult`，它本身是新排产行列表，并提供：

- `result.success` / `result.ok`；
- `result.issues`：校验报告；
- `result.unassigned`：无法安排的工序及原因；
- `result.changes`：移动、换设备、换人员的变化；
- `result.new_late_orders`：新增延期订单；
- `result.to_dict()`：完整结果。

## 运行测试

在项目根目录执行：

```bash
python -I -X utf8 tests/run_tests.py
```

或：

```bash
python -m unittest discover -s tests -v
```

当前共 27 项测试，全部使用脱敏的小型示例数据，不读取企业原始表，也不依赖在线 AI、API Key 或第三方库。

运行三个演示场景并在 `output/` 生成 JSON 报告和可用 Excel 打开的 CSV：

```bash
python -I -X utf8 demo_scenarios.py
```

## 与刘、谷的待对接事项

真实在制品、工艺、设备和技能表的字段映射及未确认规则见 **[DATA_CONTRACT.md](DATA_CONTRACT.md)**。

1. 确认 `data_loader.py` 返回的表名和列名；当前校验器兼容 `orders/operations/machines/workers/skills` 及部分中文列名。排产对象建议使用唯一的生产编号，避免同一客户订单下多个零件被误判为重复工序。
2. 刘提交 `scheduler.py` 后，将他的设备、人员、空档查询函数包装为 `params["place_task"]`，替换当前临时贪心安置器。
3. 谷的页面可先调用 `validate_schedule()` 展示问题列表；插单和故障按钮调用 `replan_schedule()`，失败时保留原计划。
4. 所有时间统一为 ISO 8601 字符串；编号按文本处理。
5. 企业原始数据不进入测试目录，提交前确认已脱敏。

## 分支约定

每次开发先从主分支建立功能分支，不在主分支直接修改。分支示例：

- `feature/he-validator-replan`
- `feature/liu-scheduler`
- `feature/gu-streamlit-ui`
