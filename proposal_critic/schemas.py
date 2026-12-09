from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


class ProblemType(StrEnum):
    LOGIC = "逻辑漏洞"
    CLARITY = "未明确条件"
    EVIDENCE = "缺少证据"


class Priority(StrEnum):
    HIGH = "高"
    MEDIUM = "中"
    LOW = "低"


class ProblemStatus(StrEnum):
    OPEN = "待澄清"
    VERIFY = "待验证"
    RESOLVED = "已解决"
    WITHDRAWN = "已撤回"
    DEFERRED = "暂缓"


class NextAction(StrEnum):
    EXPLORE = "EXPLORE"
    ASK_USER = "ASK_USER"
    REQUEST_EVIDENCE = "REQUEST_EVIDENCE"
    SUGGEST_EXPERIMENT = "SUGGEST_EXPERIMENT"
    SUMMARIZE = "SUMMARIZE"


class Problem(BaseModel):
    id: str = Field(description="稳定且简短的 ID，例如 P1")
    type: ProblemType
    priority: Priority
    source_quote: str = Field(description="对应方案原文；无法精确引用时说明")
    issue: str
    impact: str
    resolution_criteria: str
    status: ProblemStatus = ProblemStatus.OPEN
    status_reason: str = "首次发现"


class StatusChange(BaseModel):
    problem_id: str
    new_status: ProblemStatus
    reason: str


class Workflow(StrEnum):
    EXPLORE = "explore"
    REVIEW = "review"


class RoutePlan(BaseModel):
    workflow: Workflow
    reason: str
    queries: list[str] = Field(default_factory=list, max_length=2,
                               description="至多两个公开学术检索词串，不含用户私有信息；已有充分资料或无需检索时为空")


class Paper(BaseModel):
    id: str
    title: str
    authors: list[str]
    year: int | None
    url: str
    abstract: str
    provider: str
    retrieved_at: str


class SearchRecord(BaseModel):
    query: str
    paper_ids: list[str]
    status: str
    detail: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ResearchDirection(BaseModel):
    title: str
    research_question: str
    first_experiment: str
    limitation: str
    paper_ids: list[str]


class ReviewDecision(BaseModel):
    user_message: str = Field(description="首先生成面向用户的回答；讨论时只问一个主要问题，总结时给完整分析")
    understanding: str = Field(description="对目标、方法、假设和验证方法的简短理解")
    new_problems: list[Problem] = Field(default_factory=list)
    status_changes: list[StatusChange] = Field(default_factory=list)
    next_action: NextAction
    focus_problem_id: str | None = None
    rationale: str = Field(description="为什么选择这一步，供审计而非直接说服用户")
    workflow: Workflow = Workflow.REVIEW
    candidate_directions: list[ResearchDirection] = Field(default_factory=list)
    cited_paper_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_focus(self) -> "ReviewDecision":
        if self.next_action not in (NextAction.SUMMARIZE, NextAction.EXPLORE) and not self.focus_problem_id:
            raise ValueError("非总结动作必须提供 focus_problem_id")
        return self


class TurnRecord(BaseModel):
    turn: int
    user_input: str
    decision: ReviewDecision
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class PlanDraft(BaseModel):
    user_message: str = Field(min_length=1, description='完整可交接的中文 Markdown 方案；只整合用户已确认的选择，保留未验证与待确认项')


class ProposalState(BaseModel):
    session_id: str = Field(default_factory=lambda: uuid4().hex)
    proposal: str
    understanding: str = ""
    problems: list[Problem] = Field(default_factory=list)
    history: list[TurnRecord] = Field(default_factory=list)
    turn_count: int = 0
    finished: bool = False
    workflow: Workflow = Workflow.REVIEW
    routing_reason: str = ""
    papers: list[Paper] = Field(default_factory=list)
    searches: list[SearchRecord] = Field(default_factory=list)
    local_files: dict[str, str] = Field(default_factory=dict)
    plan_markdown: str = ''
    plan_source_turn: int | None = None

    def problem_map(self) -> dict[str, Problem]:
        return {problem.id: problem for problem in self.problems}
