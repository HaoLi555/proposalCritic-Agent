import asyncio
import unittest

from proposal_critic.backends import ReviewBackend
from proposal_critic.flow import ProposalCritic
from proposal_critic.schemas import ReviewDecision, ProposalState, Problem, ProblemType, Priority, NextAction
from proposal_critic.storage import SQLiteStore


class Scripted(ReviewBackend):
    def __init__(self, decisions):
        self.decisions = iter(decisions)
        self.inputs = []

    async def review(self, state, user_input):
        self.inputs.append(user_input)
        return next(self.decisions)


def problem(identifier):
    return Problem(id=identifier, type=ProblemType.CLARITY, priority=Priority.HIGH,
                   source_quote="方案原文", issue="需要澄清", impact="影响成立", resolution_criteria="给出设计")


def ask(identifier, new=None):
    return ReviewDecision(understanding="理解", new_problems=new or [],
                          next_action=NextAction.ASK_USER, focus_problem_id=identifier,
                          user_message="请说明", rationale="影响方案")


class MultiTurnTest(unittest.TestCase):
    def test_invalid_patch_is_atomic(self):
        backend = Scripted([ask("missing", [problem("P1")])])
        store = SQLiteStore(":memory:")
        critic = ProposalCritic(backend, store)
        state = critic.new_state("一份有目标、方法和多种设计约束的软件方案，需要完整讨论。")
        before = state.model_dump()
        with self.assertRaises(ValueError):
            asyncio.run(critic.step(state, "开始"))
        self.assertEqual(state.model_dump(), before)
        self.assertEqual(store.load(state.session_id).model_dump(), before)

    def test_final_turn_requests_analysis_and_preserves_open_problems(self):
        summary = ReviewDecision(understanding="总结", next_action=NextAction.SUMMARIZE,
                                 user_message="尚有 P1、P2 未解决，暂不建议上线。", rationale="达到预算")
        backend = Scripted([ask("P1", [problem("P1"), problem("P2")]), ask("P2"), summary])
        critic = ProposalCritic(backend, SQLiteStore(":memory:"), max_turns=3)
        state = critic.new_state("一份有目标、方法和多种设计约束的软件方案，需要完整讨论。")
        for text in ["开始", "说明第一项", "说明第二项"]:
            asyncio.run(critic.step(state, text))
        self.assertTrue(state.finished)
        self.assertIn("完整最终分析", backend.inputs[-1])
        self.assertEqual(len(state.problems), 2)
        self.assertTrue(all(p.status.value == "待澄清" for p in state.problems))

    def test_failed_summary_does_not_close_or_overwrite(self):
        backend = Scripted([ask("P1", [problem("P1")])])
        critic = ProposalCritic(backend, SQLiteStore(":memory:"))
        state = critic.new_state("一份有目标、方法和多种设计约束的软件方案，需要完整讨论。")
        with self.assertRaises(ValueError):
            asyncio.run(critic.step(state, "总结", finalize=True))
        self.assertFalse(state.finished)
        self.assertEqual(state.turn_count, 0)


if __name__ == "__main__":
    unittest.main()
