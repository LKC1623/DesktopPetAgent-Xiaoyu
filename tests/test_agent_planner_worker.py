from __future__ import annotations

import threading
import time

from PySide6.QtCore import QThreadPool

from app.agent import AgentPlan, AgentPlanner, AgentRequest, ToolCall, ToolRisk
from app.agent.planner_worker import AgentPlannerTask
from test_controller import wait_until


class RecordingThreadPlanner(AgentPlanner):
    def __init__(self, *, sleep_seconds: float = 0.0, raise_error: bool = False):
        self.thread_id = 0
        self.sleep_seconds = sleep_seconds
        self.raise_error = raise_error

    def plan(self, request: AgentRequest) -> AgentPlan:
        self.thread_id = threading.get_ident()
        if self.sleep_seconds:
            time.sleep(self.sleep_seconds)
        if self.raise_error:
            raise RuntimeError("SECRET_AGENT_KEY raw provider payload")
        return AgentPlan(
            tool_calls=[
                ToolCall(
                    call_id="worker-1",
                    tool_name="current_time",
                    arguments={},
                    risk=ToolRisk.READ_ONLY,
                    user_confirmation_required=False,
                )
            ]
        )


def test_planner_task_runs_outside_qt_main_thread(qapp):
    planner = RecordingThreadPlanner()
    thread_pool = QThreadPool()
    task = AgentPlannerTask(
        request_id="request-1",
        request=AgentRequest(prompt="现在几点？", request_id="request-1"),
        planner=planner,
        timeout_seconds=5.0,
    )
    completed = []
    task.signals.completed.connect(lambda request_id, plan: completed.append((request_id, plan)))

    thread_pool.start(task)

    wait_until(qapp, lambda: bool(completed))
    assert thread_pool.waitForDone(1000)
    assert completed[0][0] == "request-1"
    assert completed[0][1].tool_calls[0].tool_name == "current_time"
    assert planner.thread_id != threading.get_ident()


def test_planner_task_maps_timeout_to_safe_plan(qapp):
    planner = RecordingThreadPlanner(sleep_seconds=0.02)
    task = AgentPlannerTask(
        request_id="request-1",
        request=AgentRequest(prompt="慢请求", request_id="request-1"),
        planner=planner,
        timeout_seconds=0.001,
    )
    completed = []
    task.signals.completed.connect(lambda request_id, plan: completed.append(plan))

    task.run()

    assert completed[0].error_code == "agent_planner_timeout"


def test_planner_task_maps_exception_without_raw_payload_or_key(qapp):
    planner = RecordingThreadPlanner(raise_error=True)
    task = AgentPlannerTask(
        request_id="request-1",
        request=AgentRequest(prompt="请求", request_id="request-1"),
        planner=planner,
        timeout_seconds=5.0,
    )
    completed = []
    task.signals.completed.connect(lambda request_id, plan: completed.append(plan))

    task.run()

    assert completed[0].error_code == "agent_planner_failed"
    assert "SECRET_AGENT_KEY" not in completed[0].safe_summary
    assert "raw provider payload" not in completed[0].safe_summary
