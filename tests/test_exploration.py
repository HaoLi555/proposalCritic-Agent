import asyncio
import unittest
from unittest.mock import patch

from proposal_critic.literature import decode_abstract, search_literature, validate_citations
from proposal_critic.schemas import Paper, ProposalState, ReviewDecision, NextAction, Workflow
from proposal_critic.flow import ProposalCritic
from proposal_critic.storage import SQLiteStore
from proposal_critic.backends import ReviewBackend


RECORD = dict(title='Robot Safety Study', authors=['Author'], year=2025,
              url='https://arxiv.org/abs/2501.12345', abstract='A study of safety under shifts.', provider='fixture')


class ExplorationTest(unittest.IsolatedAsyncioTestCase):
    async def test_sources_cached_deduplicated_and_recorded(self):
        state = ProposalState(proposal='机器人安全')
        with patch('proposal_critic.literature.fetch', return_value=([RECORD, RECORD], 'ok', '')) as fetch:
            await search_literature(state, ['robot safety', 'safety robot'], lambda *a: None)
            await search_literature(state, ['robot safety'], lambda *a: None)
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(len(state.papers), 1)
        self.assertEqual(state.searches[0].paper_ids, ['L1'])
        self.assertEqual(state.searches[-1].paper_ids, ['L1'])

    async def test_failed_search_remains_failure_not_invented_evidence(self):
        state = ProposalState(proposal='机器人安全')
        with patch('proposal_critic.literature.fetch', return_value=([], 'failed', 'Timeout')):
            await search_literature(state, ['robot safety'], lambda *a: None)
        self.assertFalse(state.papers)
        self.assertEqual(state.searches[0].status, 'failed')

    async def test_sensitive_or_excessive_queries_do_not_leave_process(self):
        state = ProposalState(proposal='方向')
        with patch('proposal_critic.literature.fetch') as fetch:
            await search_literature(state, ['person@example.com', 'x' * 181], lambda *a: None)
        fetch.assert_not_called()
        self.assertTrue(all(s.status == 'rejected' for s in state.searches))

    def test_citations_must_refer_to_fetched_records(self):
        decision = ReviewDecision(user_message='基于 [L9] 提出候选方向', understanding='方向',
                                  next_action=NextAction.EXPLORE, rationale='探索')
        with self.assertRaises(ValueError):
            validate_citations(decision, [])
        paper = Paper(id='L9', **RECORD, retrieved_at='2026-12-06')
        validate_citations(decision, [paper])
        self.assertIn(paper.url, decision.user_message)

    def test_abstract_reconstructed_in_original_order(self):
        self.assertEqual(decode_abstract({'safety': [1], 'robot': [0, 2]}), 'robot safety robot')

    async def test_short_idea_can_explore_then_transition_and_reload(self):
        class Backend(ReviewBackend):
            async def review(self, state, user_input):
                return ReviewDecision(user_message='候选研究问题' if state.turn_count == 0 else '验证实验条件',
                                      understanding='用户已有选择', next_action=NextAction.EXPLORE if state.turn_count == 0 else NextAction.SUMMARIZE,
                                      rationale='阶段转换', workflow=Workflow.EXPLORE if state.turn_count == 0 else Workflow.REVIEW)
        store = SQLiteStore(':memory:')
        critic = ProposalCritic(Backend(), store)
        state = critic.new_state('机器人安全泛化')
        await critic.step(state, state.proposal)
        state = store.load(state.session_id)
        self.assertEqual(state.workflow, Workflow.EXPLORE)
        self.assertFalse(state.finished)
        self.assertFalse(state.problems)
        await critic.step(state, '已经明确场景、方法与对照实验，请审查。')
        self.assertEqual(store.load(state.session_id).workflow, Workflow.REVIEW)


if __name__ == '__main__':
    unittest.main()
