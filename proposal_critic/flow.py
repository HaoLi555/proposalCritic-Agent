from __future__ import annotations

import os

from .backends import ReviewBackend, create_backend
from .schemas import NextAction, ProposalState, ReviewDecision, TurnRecord, PlanDraft
from .storage import SQLiteStore
from .config import database_path


class ProposalCritic:
    def __init__(
        self,
        backend: ReviewBackend | None = None,
        store: SQLiteStore | None = None,
        max_turns: int | None = None,
    ):
        self.backend = backend or create_backend()
        self.store = store or SQLiteStore(
            database_path()
        )
        self.max_turns = max_turns or int(os.getenv("PROPOSAL_CRITIC_MAX_TURNS", "12"))
        if self.max_turns < 1:
            raise ValueError("最大轮数必须大于零")

    def new_state(self, proposal: str) -> ProposalState:
        proposal = proposal.strip()
        if not proposal:
            raise ValueError("请输入研究方向或方案")
        state = ProposalState(proposal=proposal)
        self.store.save(state)
        return state

    async def step(self, state: ProposalState, user_input: str, *, finalize: bool = False) -> ReviewDecision:
        if state.finished:
            raise ValueError("该会话已经结束")
        if state.turn_count >= self.max_turns:
            state.finished = True
            self.store.save(state)
            raise ValueError("已达到最大轮数，请查看阶段总结")

        if not user_input.strip():
            raise ValueError("请输入补充内容")
        working = state.model_copy(deep=True)
        must_finish = finalize or state.turn_count + 1 >= self.max_turns
        request = user_input.strip()
        if must_finish:
            request += "\n本次讨论到此结束。请返回 SUMMARIZE，给出完整最终分析，保留未解决和待验证事项，不能为结案而把问题全部关闭。"
        decision = await self.backend.review(working, request)
        if must_finish and decision.next_action != NextAction.SUMMARIZE:
            raise ValueError("模型没有返回最终分析，请重试；原会话未被修改")
        self.backend.emit('status', '正在更新问题清单并保存本轮讨论')
        self._apply(working, user_input, decision)
        self.store.save(working)
        state.__dict__.update(working.__dict__)
        return decision

    def _apply(
        self, state: ProposalState, user_input: str, decision: ReviewDecision
    ) -> None:
        known = state.problem_map()
        for problem in decision.new_problems:
            if problem.id in known:
                raise ValueError(f"新增问题 ID 已存在：{problem.id}")
            state.problems.append(problem)
            known[problem.id] = problem

        for change in decision.status_changes:
            if change.problem_id not in known:
                raise ValueError(f"状态变更引用未知问题：{change.problem_id}")
            known[change.problem_id].status = change.new_status
            known[change.problem_id].status_reason = change.reason

        if decision.focus_problem_id and decision.focus_problem_id not in known:
            raise ValueError(f"焦点引用未知问题：{decision.focus_problem_id}")

        state.plan_markdown = ''
        state.plan_source_turn = None
        state.understanding = decision.understanding
        state.workflow = decision.workflow
        state.turn_count += 1
        state.history.append(
            TurnRecord(
                turn=state.turn_count,
                user_input=user_input,
                decision=decision,
            )
        )
        if decision.next_action == NextAction.SUMMARIZE:
            state.finished = True

    async def prepare_plan(self, state):
        if not state.history:
            raise ValueError('请先讨论方案，再生成交接草稿。')
        from .plan import append_review_record
        draft = PlanDraft.model_validate(await self.backend.draft_plan(state.model_copy(deep=True)))
        working = state.model_copy(deep=True)
        working.plan_markdown = append_review_record(draft.user_message, working)
        working.plan_source_turn = working.turn_count
        self.store.save(working)
        state.__dict__.update(working.__dict__)
        return PlanDraft(user_message=working.plan_markdown)

    def reopen(self, state):
        if state.turn_count >= self.max_turns:
            raise ValueError('已达到本会话轮数上限，请另开会话并读取已有 PLAN.md。')
        working = state.model_copy(deep=True)
        working.finished = False
        working.plan_markdown = ''
        working.plan_source_turn = None
        self.store.save(working)
        state.__dict__.update(working.__dict__)
