import asyncio
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from proposal_critic.config import database_path, load_config, save_config
from proposal_critic.local_files import LocalFiles
from proposal_critic.schemas import ProposalState


class LocalIntegrationTest(unittest.TestCase):
    def test_file_boundaries_and_reading(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'work'
            root.mkdir()
            (root / '设计 方案.md').write_text('中文设计正文', encoding='utf-8')
            (root / 'config.json').write_text('{"api_key":"test-only"}')
            (root / '.env').write_text('SECRET=test')
            (root / 'large.txt').write_text('x' * 40001)
            (Path(folder) / 'outside.txt').write_text('outside')
            (root / 'link.txt').symlink_to(Path(folder) / 'outside.txt')
            files = LocalFiles(root)
            self.assertIn('中文设计正文', files.read('设计 方案.md'))
            for name in ['../outside.txt', 'link.txt', 'config.json', '.env', 'large.txt']:
                with self.subTest(name=name), self.assertRaises(ValueError):
                    files.read(name)
            self.assertNotIn('config.json', files.list())
            self.assertNotIn('link.txt', files.list())

    def test_model_tool_stores_actual_file_content(self):
        from agents.tool_context import ToolContext
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'proposal.md').write_text('唯一核验标记：file-tool-verified')
            state = ProposalState(proposal='请读取 proposal.md')
            tools = LocalFiles(folder).tools(state, lambda *args: None)
            context = ToolContext(context=None, tool_name='read_local_file', tool_call_id='fixture', tool_arguments='{}')
            result = asyncio.run(tools[1].on_invoke_tool(context, '{"path":"proposal.md"}'))
            self.assertIn('file-tool-verified', result)
            self.assertEqual(state.local_files['proposal.md'], result)
            rejected = asyncio.run(tools[1].on_invoke_tool(context, '{"path":"../outside.md"}'))
            self.assertIn('读取失败', rejected)
            self.assertEqual(len(state.local_files), 1)

    def test_user_configuration_and_workspace_database(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            'XDG_CONFIG_HOME': folder + '/config', 'XDG_DATA_HOME': folder + '/state'
        }, clear=True), patch('proposal_critic.config.SOURCE_ROOT', Path(folder) / 'package'):
            path = save_config({'api_key': 'fixture', 'model': 'fixture-model'})
            self.assertEqual(load_config()['api_key'], 'fixture')
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            with patch.dict(os.environ, {'OPENAI_API_KEY': 'env-fixture'}):
                self.assertEqual(load_config()['api_key'], 'env-fixture')
            self.assertNotEqual(database_path(Path(folder) / 'a'), database_path(Path(folder) / 'b'))

    def test_new_profile_does_not_inherit_legacy_provider_url(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            'XDG_CONFIG_HOME': folder + '/user'
        }, clear=True), patch('proposal_critic.config.SOURCE_ROOT', Path(folder)):
            (Path(folder) / 'pyproject.toml').write_text('')
            (Path(folder) / 'config.json').write_text(json.dumps({
                'api_key': 'old-fixture', 'api_url': 'https://legacy.invalid/v1', 'model': 'legacy'
            }))
            save_config({'api_key': 'new-fixture', 'model': 'gpt-5-mini'})
            config = load_config()
            self.assertEqual(config['api_key'], 'new-fixture')
            self.assertNotIn('api_url', config)

    def test_cli_file_json_and_plain_commands(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'proposal.md'
            path.write_text('通过增加 Point Tracking 监督来提高 OOD 抓取能力，并比较最终成功率。')
            common = [sys.executable, '-m', 'proposal_critic.cli']
            result = subprocess.run(common + ['review', '--mode', 'demo', '--workspace', folder,
                '--db', folder + '/state.db', '--file', 'proposal.md', '--json'],
                capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(result.stdout)['next_action'], 'ASK_USER')
            result = subprocess.run(common + ['chat', '--mode', 'demo', '--workspace', folder,
                '--db', folder + '/state.db', '--plain'], input='/files\n/help\n/sessions\n/quit\n',
                capture_output=True, text=True, check=True)
            self.assertIn('proposal.md', result.stderr)
            self.assertIn('/web', result.stderr)
            self.assertNotIn('\x1b', result.stdout)

    def test_web_restores_terminal_session_and_publishes_handoff(self):
        from streamlit.testing.v1 import AppTest
        from proposal_critic.backends import DemoBackend
        from proposal_critic.flow import ProposalCritic
        from proposal_critic.storage import SQLiteStore
        with tempfile.TemporaryDirectory() as folder:
            db = folder + '/sessions.db'
            store = SQLiteStore(db)
            critic = ProposalCritic(DemoBackend(), store)
            state = critic.new_state('通过 Point Tracking 提升 OOD 抓取能力，比较最终成功率。')
            asyncio.run(critic.step(state, state.proposal))
            with patch.dict(os.environ, {'PROPOSAL_CRITIC_DB': db, 'PROPOSAL_CRITIC_WORKSPACE': folder,
                'PROPOSAL_CRITIC_SESSION': state.session_id, 'PROPOSAL_CRITIC_HANDOFF': folder + '/handoff'}), \
                patch('proposal_critic.backends.create_backend', return_value=DemoBackend()):
                app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py')).run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state['critic_state'].session_id, state.session_id)
                response = next(x for x in app.text_area if x.label == '你的补充')
                response.input('这里的 OOD 专指未见视角，按场景划分训练和测试。')
                next(x for x in app.button if x.label == '提交补充').click().run()
                self.assertFalse(app.exception)
                self.assertEqual(store.load(state.session_id).turn_count, 2)
                self.assertEqual(Path(folder + '/handoff').read_text(), state.session_id)


if __name__ == '__main__':
    unittest.main()
