import asyncio
import json
import unittest
from proposal_critic.progress import message_preview, run_turn
from proposal_critic.backends import ReviewBackend
from proposal_critic.flow import ProposalCritic
from proposal_critic.storage import SQLiteStore


class SleepingBackend(ReviewBackend):
    cancelled = False
    async def review(self, state, user_input):
        self.emit('status', '请求已发起，等待模型返回')
        try:
            await asyncio.sleep(60)
        finally:
            self.cancelled = True


class ProgressTest(unittest.TestCase):
    def test_preview_handles_every_chunk_boundary(self):
        message = '中文\n带"引号"与反斜杠\\和 emoji 🙂'
        for ascii_mode in [False, True]:
            encoded = json.dumps({'understanding': '不展示这段内容', 'user_message': message,
                                  'rationale': '不展示'}, ensure_ascii=ascii_mode)
            last = ''
            for index in range(len(encoded) + 1):
                partial = message_preview(encoded[:index])
                self.assertTrue(message.startswith(partial), repr(partial))
                self.assertTrue(partial.startswith(last))
                last = partial
            self.assertEqual(last, message)

    def test_nested_message_and_quoted_key_are_not_displayed(self):
        encoded = json.dumps({'new_problems': [{'user_message': '不得展示'}],
                              'understanding': '包含 "user_message": "不得展示"',
                              'user_message': '正确回复'}, ensure_ascii=False)
        for i in range(len(encoded) + 1):
            self.assertTrue('正确回复'.startswith(message_preview(encoded[:i])))

    def test_timeout_cancels_and_does_not_commit(self):
        backend = SleepingBackend()
        store = SQLiteStore(':memory:')
        critic = ProposalCritic(backend, store)
        state = critic.new_state('这里是一份长度足够的软件设计方案，用于检查超时是否损坏已保存的讨论。')
        updates = []
        with self.assertRaises(TimeoutError):
            asyncio.run(run_turn(critic, state, '开始', lambda *args: updates.append(args), timeout=0.03))
        self.assertTrue(backend.cancelled)
        self.assertEqual(state.turn_count, 0)
        self.assertEqual(store.load(state.session_id).turn_count, 0)
        self.assertGreaterEqual(len(updates), 2)
        self.assertIsNone(backend.on_progress)
