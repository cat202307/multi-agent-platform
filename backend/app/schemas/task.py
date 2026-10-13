"""任务相关数据模型。"""

from enum import Enum

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING_HUMAN = "waiting_human"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskCreateRequest(BaseModel):
    goal: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="用户的总目标，如：调研某技术并生成报告",
    )
    scenario: str | None = Field(
        None,
        description="业务场景，留空自动识别（默认 research_report）",
    )


class TaskResumeRequest(BaseModel):
    approved: bool = Field(..., description="人工是否批准")
    feedback: str = Field("", max_length=2000, description="驳回时的修改意见")


class AgentStep(BaseModel):
    step_index: int
    agent: str = Field(..., description="执行该步的Agent名称")
    action: str
    output: str | None = None
    started_at: str | None = None


class TaskResponse(BaseModel):
    task_id: str
    status: TaskStatus
    goal: str
    scenario: str = "research_report"
    steps: list[AgentStep] = Field(default_factory=list)
    report: str | None = None
    error: str | None = None
