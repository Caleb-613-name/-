"""一木乐业智能排产与进度管控系统 —— 最小可用 Web 界面。

启动：python -m streamlit run app.py
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from data_loader import (
    DataLoaderError,
    build_excel_bytes,
    load_data,
    load_demo_data,
)
from replan import ReplanError, replan_schedule
from scheduler import generate_schedule, default_schedule_start
from validator import as_text, get_field, validate_schedule


ROOT = Path(__file__).resolve().parent
TEMPLATE_PATH = ROOT / "data" / "import_template.xlsx"

SCREEN_COLUMNS = {
    "order_id": "生产编号/订单",
    "product_id": "图号/产品",
    "operation_id": "工序",
    "sequence": "顺序",
    "machine_id": "设备",
    "worker_id": "人员",
    "start_time": "开始时间",
    "end_time": "结束时间",
    "due_date": "交期",
    "delay_hours": "延期小时",
    "status": "状态",
    "version": "版本",
    "note": "备注",
}

ISSUE_LABELS = {
    "issue_type": "问题类型",
    "severity": "级别",
    "order_id": "订单",
    "operation_id": "工序",
    "machine_id": "设备",
    "worker_id": "人员",
    "conflict_time": "冲突时间/交期",
    "delay_hours": "延期小时",
    "message": "中文说明",
}


def init_state() -> None:
    defaults = {
        "data": None,
        "schedule": None,
        "issues": None,
        "schedule_start": default_schedule_start(),
        "version": "v1",
        "previous_schedule": None,
        "previous_issues": None,
        "flash": "",
        "last_changes": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    if st.session_state.data is None:
        st.session_state.data = load_demo_data()


def reset_schedule() -> None:
    st.session_state.schedule = None
    st.session_state.issues = None
    st.session_state.version = "v1"
    st.session_state.previous_schedule = None
    st.session_state.previous_issues = None
    st.session_state.last_changes = None


def replace_schedule(result: list[dict], issues, version: str, message: str, changes=None) -> None:
    st.session_state.previous_schedule = deepcopy(st.session_state.schedule)
    st.session_state.previous_issues = st.session_state.issues
    st.session_state.schedule = list(result)
    st.session_state.issues = issues
    st.session_state.version = version
    st.session_state.flash = message
    st.session_state.last_changes = changes
    st.rerun()


def schedule_dataframe(rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    columns = [column for column in SCREEN_COLUMNS if column in df.columns]
    return df[columns].rename(columns=SCREEN_COLUMNS)


def issue_dataframe(issues) -> pd.DataFrame:
    if not issues:
        return pd.DataFrame()
    rows = []
    for issue in issues:
        rows.append({key: issue.get(key, "") for key in ISSUE_LABELS})
    return pd.DataFrame(rows).rename(columns=ISSUE_LABELS)


def render_schedule_tab() -> None:
    schedule = st.session_state.schedule
    if not schedule:
        st.info("请先点击左侧“开始排产”。")
        return
    df = pd.DataFrame(schedule)
    order_ids = sorted({as_text(value) for value in df.get("order_id", []) if as_text(value)})
    selected = st.multiselect("筛选生产编号/订单", options=order_ids, default=[])
    filtered = [
        row for row in schedule
        if not selected or as_text(get_field(row, "order_id")) in selected
    ]
    st.dataframe(schedule_dataframe(filtered), hide_index=True)


def render_gantt_tab() -> None:
    schedule = st.session_state.schedule
    if not schedule:
        st.info("生成排产后显示设备时间图。")
        return
    rows = [
        row for row in schedule
        if row.get("start_time") and row.get("end_time") and row.get("machine_id")
    ]
    if not rows:
        st.warning("没有可绘制的已安排工序。")
        return
    df = pd.DataFrame(rows)
    df["start"] = pd.to_datetime(df["start_time"])
    df["end"] = pd.to_datetime(df["end_time"])
    fig = px.timeline(
        df,
        x_start="start",
        x_end="end",
        y="machine_id",
        color="order_id",
        hover_data={
            "operation_id": True,
            "worker_id": True,
            "start_time": True,
            "end_time": True,
            "order_id": False,
            "start": False,
            "end": False,
        },
    )
    fig.update_yaxes(title="设备", autorange="reversed")
    fig.update_xaxes(title="时间")
    fig.update_layout(height=max(360, df["machine_id"].nunique() * 80), legend_title_text="订单")
    st.plotly_chart(fig)


def render_issues_tab() -> None:
    issues = st.session_state.issues
    if issues is None:
        st.info("生成排产后自动执行校验。")
        return
    if issues.ok and not issues.warnings:
        st.success("校验通过：未发现硬冲突、漏排或延期警告。")
    else:
        if issues.errors:
            st.error(f"发现 {len(issues.errors)} 个硬冲突/未安排问题。")
            st.dataframe(issue_dataframe(issues.errors), hide_index=True)
        if issues.warnings:
            st.warning(f"发现 {len(issues.warnings)} 条警告。")
            st.dataframe(issue_dataframe(issues.warnings), hide_index=True)
    st.caption("延期属于警告；设备重叠、人员冲突、工序颠倒、技能不符和停机冲突属于硬错误。")


def render_data_tab() -> None:
    data = st.session_state.data
    table_labels = {
        "orders": "订单/在制品",
        "operations": "工艺路线",
        "machines": "设备",
        "workers": "人员",
        "skills": "技能",
        "calendars": "停机日历",
    }
    options = [key for key in table_labels if data.get(key)]
    if not options:
        st.info("暂无可预览数据。")
        return
    selected = st.selectbox("选择数据表", options, format_func=lambda key: table_labels[key])
    st.dataframe(pd.DataFrame(data.get(selected, [])), hide_index=True)


def render_urgent_tab() -> None:
    schedule = st.session_state.schedule
    data = st.session_state.data
    if not schedule:
        st.info("请先生成基础排产，再进行紧急插单。")
        return
    product_ids = sorted({
        as_text(get_field(operation, "product_id"))
        for operation in data.get("operations", [])
        if as_text(get_field(operation, "product_id"))
    })
    default_due = datetime.now().replace(hour=18, minute=0, second=0, microsecond=0) + timedelta(days=3)
    with st.form("urgent_order_form"):
        st.subheader("新增紧急订单")
        col1, col2, col3 = st.columns(3)
        order_id = col1.text_input("生产编号/订单号", value="U-DEMO-001")
        product_id = col2.selectbox("产品/图号", options=product_ids)
        quantity = col3.number_input("数量", min_value=1, value=1)
        col4, col5 = st.columns(2)
        due_date = col4.datetime_input("客户交期", value=default_due)
        baseline = col5.datetime_input("重排基准时间（此前开工保持不动）", value=st.session_state.schedule_start)
        priority = st.number_input("优先级（越大越优先）", min_value=0, value=10)
        submitted = st.form_submit_button("紧急插单并重排")

    if submitted:
        event = {
            "type": "urgent_order",
            "order": {
                "order_id": order_id.strip(),
                "product_id": product_id,
                "quantity": quantity,
                "priority": priority,
                "due_date": due_date.isoformat(),
                "status": "未开始",
            },
        }
        try:
            result = replan_schedule(
                schedule,
                event,
                data,
                {"replan_time": baseline, "version": "urgent_v2"},
            )
        except ReplanError as exc:
            st.error(f"无法执行插单，原计划未改变：{exc}")
            return
        if not result.success:
            st.error(result.message + " 原计划未替换，请查看以下问题。")
            st.dataframe(issue_dataframe(result.issues.errors), hide_index=True)
            return
        replace_schedule(
            result,
            result.issues,
            "urgent_v2",
            f"紧急插单完成：{result.message}",
            {"changes": result.changes, "new_late_orders": result.new_late_orders},
        )


def render_failure_tab() -> None:
    schedule = st.session_state.schedule
    data = st.session_state.data
    if not schedule:
        st.info("请先生成基础排产，再模拟设备故障。")
        return
    machine_ids = sorted({
        as_text(get_field(machine, "machine_id"))
        for machine in data.get("machines", [])
        if as_text(get_field(machine, "machine_id"))
    })
    with st.form("machine_failure_form"):
        st.subheader("设备故障重排")
        machine_id = st.selectbox("故障设备", options=machine_ids)
        col1, col2, col3 = st.columns(3)
        fault_start = col1.datetime_input("故障开始", value=st.session_state.schedule_start)
        fault_end = col2.datetime_input("故障结束", value=st.session_state.schedule_start + timedelta(hours=4))
        baseline = col3.datetime_input("重排基准时间", value=st.session_state.schedule_start)
        reason = st.text_input("原因", value="设备突发故障")
        submitted = st.form_submit_button("加入故障时段并重排")

    if submitted:
        event = {
            "type": "machine_failure",
            "machine_id": machine_id,
            "start_time": fault_start.isoformat(),
            "end_time": fault_end.isoformat(),
            "reason": reason,
        }
        try:
            result = replan_schedule(
                schedule,
                event,
                data,
                {"replan_time": baseline, "version": "failure_v2"},
            )
        except ReplanError as exc:
            st.error(f"无法执行故障重排，原计划未改变：{exc}")
            return
        if not result.success:
            st.error(result.message + " 原计划未替换，请查看以下问题。")
            st.dataframe(issue_dataframe(result.issues.errors), hide_index=True)
            return
        replace_schedule(
            result,
            result.issues,
            "failure_v2",
            f"设备故障重排完成：{result.message}",
            {"changes": result.changes, "new_late_orders": result.new_late_orders},
        )


def main() -> None:
    st.set_page_config(page_title="一木乐业智能排产", page_icon="🏭", layout="wide")
    init_state()

    st.title("一木乐业智能排产与进度管控")
    st.caption("WJ-2026-04 · 最小可用版本 · 本地运行，不依赖在线 AI")

    if st.session_state.flash:
        st.success(st.session_state.flash)
        st.session_state.flash = ""

    with st.sidebar:
        st.header("1. 数据")
        source = st.radio("数据来源", ["内置示例数据", "上传标准 Excel"], horizontal=False)
        if source == "内置示例数据":
            if st.button("重新载入示例数据"):
                try:
                    st.session_state.data = load_demo_data()
                    reset_schedule()
                    st.success("示例数据已载入。")
                    st.rerun()
                except DataLoaderError as exc:
                    st.error(str(exc))
        else:
            uploaded = st.file_uploader("上传 xlsx / xls / xlsm", type=["xlsx", "xls", "xlsm"])
            if uploaded is not None and st.button("读取并导入"):
                try:
                    st.session_state.data = load_data(uploaded)
                    reset_schedule()
                    st.success("数据导入成功。")
                    st.rerun()
                except DataLoaderError as exc:
                    st.error(str(exc))
        if TEMPLATE_PATH.exists():
            st.download_button(
                "下载 Excel 导入模板",
                data=TEMPLATE_PATH.read_bytes(),
                file_name="一木乐业排产导入模板.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

        warnings = st.session_state.data.get("warnings", [])
        for warning in warnings:
            st.warning(warning)

        st.header("2. 排产参数")
        schedule_start = st.datetime_input(
            "计划开始时间",
            value=st.session_state.schedule_start,
            key="schedule_start_input",
        )
        st.session_state.schedule_start = schedule_start
        priority_first = st.checkbox("先按优先级，再按交期", value=False)
        if st.button("开始排产", type="primary"):
            try:
                schedule = generate_schedule(
                    st.session_state.data,
                    {"schedule_start": schedule_start, "priority_first": priority_first},
                )
                issues = validate_schedule(schedule, st.session_state.data)
                st.session_state.schedule = schedule
                st.session_state.issues = issues
                st.session_state.version = "v1"
                st.session_state.previous_schedule = None
                st.session_state.previous_issues = None
                st.session_state.last_changes = None
                st.rerun()
            except Exception as exc:
                st.error(f"排产失败：{exc}")

        if st.session_state.schedule:
            st.header("3. 结果")
            issues = st.session_state.issues
            st.caption(f"当前版本：{st.session_state.version}")
            excel_bytes = build_excel_bytes(st.session_state.schedule, issues)
            st.download_button(
                "导出当前计划 Excel",
                data=excel_bytes,
                file_name=f"排产结果_{st.session_state.version}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            if st.session_state.previous_schedule is not None and st.button("撤销上次重排"):
                st.session_state.schedule = st.session_state.previous_schedule
                st.session_state.issues = st.session_state.previous_issues
                st.session_state.version = "v1"
                st.session_state.previous_schedule = None
                st.session_state.previous_issues = None
                st.rerun()

    schedule = st.session_state.schedule
    issues = st.session_state.issues
    if schedule and issues:
        scheduled_count = sum(1 for row in schedule if row.get("start_time") and row.get("end_time"))
        unscheduled_count = len(schedule) - scheduled_count
        late_count = sum(1 for issue in issues if issue["issue_type"] == "LATE_ORDER")
        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("排产行数", len(schedule))
        col2.metric("已安排工序", scheduled_count)
        col3.metric("无法安排", unscheduled_count)
        col4.metric("延期订单", late_count)
        col5.metric("硬冲突", len(issues.errors))

    if st.session_state.last_changes:
        changes = st.session_state.last_changes
        with st.expander(
            f"本次重排变化：{len(changes['changes'])} 道工序；新增延期订单："
            f"{', '.join(changes['new_late_orders']) or '无'}",
            expanded=False,
        ):
            st.dataframe(pd.DataFrame(changes["changes"]), hide_index=True)

    tabs = st.tabs(["排产明细", "设备甘特图", "校验与延期", "紧急插单", "设备故障", "数据预览"])
    with tabs[0]:
        render_schedule_tab()
    with tabs[1]:
        render_gantt_tab()
    with tabs[2]:
        render_issues_tab()
    with tabs[3]:
        render_urgent_tab()
    with tabs[4]:
        render_failure_tab()
    with tabs[5]:
        render_data_tab()


if __name__ == "__main__":
    main()
