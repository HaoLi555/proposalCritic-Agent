"""Live regression: vague idea -> literature discussion -> concrete proposal review."""
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from proposal_critic.backends import AgentsSDKBackend
from proposal_critic.flow import ProposalCritic
from proposal_critic.storage import SQLiteStore
from proposal_critic.progress import run_turn


async def main():
    directory = ROOT / 'examples' / 'exploration'
    inputs = json.loads((directory / 'inputs.json').read_text())
    backend = AgentsSDKBackend()
    store = SQLiteStore(ROOT / 'data' / 'exploration-smoke.db')
    critic = ProposalCritic(backend, store)
    # Reuse the actual first smoke turn when available; never synthesize outputs.
    state = next((s for s in store.list_sessions(100) if s.proposal == inputs[0] and s.history), None)
    if state is None:
        state = critic.new_state(inputs[0])
    last_tick = -5
    def progress(label, elapsed, preview):
        nonlocal last_tick
        if int(elapsed) - last_tick >= 5:
            print(f'[{elapsed:.0f}s] {label}', flush=True)
            last_tick = int(elapsed)
    def save():
        payload = {'model': backend.model_name, 'input_source': '开发者编写的合成用户输入；非真实用户研究',
                   'state': state.model_dump(mode='json')}
        (directory / 'session.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2))
        lines = ['# 从研究方向到方案审查：真实 API 记录', '', '用户回答为合成输入，检索与 Agent 输出均实际执行。', '']
        for turn in state.history:
            lines += [f'## 第 {turn.turn} 轮 · {turn.decision.workflow.value}', '### 用户', turn.user_input,
                      '### Agent', turn.decision.user_message, '']
        lines += ['## 检索记录', '']
        lines += [f'- {s.query}：{s.status}，文献 {s.paper_ids}' for s in state.searches]
        (directory / 'TRANSCRIPT.md').write_text('\n\n'.join(lines))
    try:
        save()
        for text in inputs[state.turn_count:]:
            last_tick = -5
            await run_turn(critic, state, text, progress)
            save()
            print(f'turn={state.turn_count}, workflow={state.workflow.value}, papers={len(state.papers)}', flush=True)
    finally:
        await backend.client.close()


if __name__ == '__main__':
    asyncio.run(main())
