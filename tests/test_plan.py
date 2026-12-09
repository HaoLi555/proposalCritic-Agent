import tempfile
import unittest
from pathlib import Path

from proposal_critic.backends import ReviewBackend
from proposal_critic.flow import ProposalCritic
from proposal_critic.schemas import PlanDraft, ProposalState, ReviewDecision, NextAction, Problem, ProblemType, Priority, ProblemStatus
from proposal_critic.storage import SQLiteStore
from proposal_critic.plan import save_plan, saved_plan_content


class Backend(ReviewBackend):
    async def review(self, state, text):
        return ReviewDecision(user_message='请继续确认', understanding=text,
                              next_action=NextAction.EXPLORE, rationale='test')

    async def draft_plan(self, state):
        return PlanDraft(user_message='# 已确认的方案\n\n- [ ] 实现排他约束\n- [ ] 并发验证，尚未执行')


class PlanTest(unittest.IsolatedAsyncioTestCase):
    async def test_preview_save_and_invalidation(self):
        with tempfile.TemporaryDirectory() as d:
            store = SQLiteStore(Path(d)/'sessions.db')
            critic = ProposalCritic(Backend(), store)
            state = critic.new_state('预约方案')
            with self.assertRaises(ValueError):
                save_plan(state, d)
            await critic.step(state, '确认使用排他约束，测试未执行')
            state.problems.append(Problem(id='P1',type=ProblemType.EVIDENCE,priority=Priority.HIGH,
                source_quote='未测试',issue='并发性能缺少证据',impact='可能冲突',resolution_criteria='执行50并发用例',status=ProblemStatus.VERIFY))
            await critic.prepare_plan(state)
            self.assertFalse((Path(d)/'PLAN.md').exists())
            self.assertEqual(state.plan_source_turn, 1)
            exported = save_plan(store.load(state.session_id), d)
            self.assertIn('尚未执行', exported.read_text())
            self.assertIn('不代表实现完成', exported.read_text())
            self.assertIn('并发性能缺少证据', exported.read_text())
            with self.assertRaises(ValueError):
                save_plan(state, d)
            await critic.step(state, '改变实现方案')
            self.assertFalse(state.plan_markdown)
            with self.assertRaises(ValueError):
                save_plan(state, d, 'PLAN-v2.md')

    async def test_cannot_write_outside_workspace_or_follow_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)/'work'; root.mkdir()
            state = ProposalState(proposal='test', plan_markdown='draft', plan_source_turn=0)
            outside = Path(d)/'outside.md'; outside.write_text('keep')
            for name in ['../outside.md', str(outside), '.hidden.md', 'file.txt']:
                with self.subTest(name=name), self.assertRaises(ValueError):
                    save_plan(state, root, name)
            (root/'PLAN.md').symlink_to(outside)
            with self.assertRaises(ValueError):
                save_plan(state, root)
            self.assertEqual(outside.read_text(), 'keep')

    async def test_failed_generation_preserves_draft(self):
        class Failing(Backend):
            async def draft_plan(self, state):
                raise RuntimeError('offline')
        with tempfile.TemporaryDirectory() as d:
            store = SQLiteStore(Path(d)/'s.db')
            critic = ProposalCritic(Backend(), store)
            state = critic.new_state('方案')
            await critic.step(state, '确认方案')
            await critic.prepare_plan(state)
            before = state.model_dump()
            critic.backend = Failing()
            with self.assertRaises(RuntimeError):
                await critic.prepare_plan(state)
            self.assertEqual(state.model_dump(), before)
            self.assertEqual(store.load(state.session_id).model_dump(), before)

    async def test_web_save_requires_checkbox_and_writes_actual_draft(self):
        import os
        from unittest.mock import patch
        from streamlit.testing.v1 import AppTest
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'session.db'
            store=SQLiteStore(db)
            critic=ProposalCritic(Backend(),store)
            state=critic.new_state('方案');await critic.step(state,'确认');await critic.prepare_plan(state)
            with patch.dict(os.environ,{'PROPOSAL_CRITIC_DB':str(db),'PROPOSAL_CRITIC_WORKSPACE':d,
                'PROPOSAL_CRITIC_SESSION':state.session_id}),patch('proposal_critic.backends.create_backend',return_value=Backend()):
                app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
                self.assertFalse(app.exception)
                button=next(b for b in app.button if b.label=='确认并保存方案')
                self.assertTrue(button.disabled)
                app.checkbox[0].check().run()
                next(b for b in app.button if b.label=='确认并保存方案').click().run()
                self.assertFalse(app.exception)
                self.assertEqual((Path(d)/'PLAN.md').read_text(),saved_plan_content(state))

    async def test_reopen_preserves_discussion_and_invalidates_preview(self):
        with tempfile.TemporaryDirectory() as d:
            critic=ProposalCritic(Backend(),SQLiteStore(Path(d)/'s.db'))
            state=critic.new_state('方案');await critic.step(state,'确认');await critic.prepare_plan(state)
            state.finished=True;critic.store.save(state)
            critic.reopen(state)
            self.assertFalse(state.finished)
            self.assertEqual(len(state.history),1)
            self.assertFalse(state.plan_markdown)
