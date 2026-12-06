from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

from proposal_critic.backends import DemoBackend
from proposal_critic.flow import ProposalCritic
from proposal_critic.schemas import NextAction, ProblemStatus
from proposal_critic.storage import SQLiteStore


class FlowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.store = SQLiteStore(Path(self.tempdir.name) / "test.db")
        self.critic = ProposalCritic(backend=DemoBackend(), store=self.store)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_problem_is_created_and_persisted(self) -> None:
        proposal = "通过增加 Point Tracking 监督来提高 OOD 抓取能力，并比较最终成功率。"
        state = self.critic.new_state(proposal)
        decision = asyncio.run(self.critic.step(state, proposal))
        self.assertEqual(decision.next_action, NextAction.ASK_USER)
        self.assertEqual(len(state.problems), 1)
        loaded = self.store.load(state.session_id)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.problems[0].id, "P1")

    def test_follow_up_updates_same_problem(self) -> None:
        proposal = "通过增加 Point Tracking 监督来提高 OOD 抓取能力，并比较最终成功率。"
        state = self.critic.new_state(proposal)
        asyncio.run(self.critic.step(state, proposal))
        asyncio.run(self.critic.step(state, "这里的 OOD 专指未见视角，按场景划分训练和测试。"))
        self.assertEqual(len(state.problems), 1)
        self.assertEqual(state.problems[0].status, ProblemStatus.RESOLVED)
        self.assertTrue(state.finished)

    def test_well_specified_case_can_finish_without_problem(self) -> None:
        proposal = "目标是降低冲突率。方法是增加资源锁。使用脱敏日志回放验证，以冲突率低于0.5%为成功标准。"
        state = self.critic.new_state(proposal)
        decision = asyncio.run(self.critic.step(state, proposal))
        self.assertEqual(decision.next_action, NextAction.SUMMARIZE)
        self.assertEqual(state.problems, [])


if __name__ == "__main__":
    unittest.main()
