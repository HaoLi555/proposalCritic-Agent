"""Real API reviews with clearly labelled, fact-card-grounded simulated users."""
from __future__ import annotations
import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from proposal_critic.backends import AgentsSDKBackend
from proposal_critic.flow import ProposalCritic
from proposal_critic.storage import SQLiteStore


def export(state, directory, model):
    payload = {"mode": "live-api", "model": model,
               "user_source": "LLM simulated from authored fact cards; not real user evidence",
               "exported_at": datetime.now(timezone.utc).isoformat(),
               "state": state.model_dump(mode="json")}
    (directory / "session.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2))
    parts = ["# 完整多轮讨论记录", "", f"实际 API 模型：{model}",
             "用户回答由模型根据事先编写的事实卡模拟，不是真实用户使用证明；Agent 输出为实际 API 返回。", ""]
    for t in state.history:
        parts += [f"## 第 {t.turn} 轮", "", "### 用户", t.user_input, "", "### Agent", t.decision.user_message, ""]
        parts += ["状态变更：" + ("；".join(f"{c.problem_id} → {c.new_status.value}：{c.reason}" for c in t.decision.status_changes) or "无"), ""]
    parts += ["## 最终问题清单", ""]
    for p in state.problems:
        parts += [f"- {p.id} [{p.priority.value}/{p.status.value}] {p.issue} 解决条件：{p.resolution_criteria}"]
    (directory / "TRANSCRIPT.md").write_text("\n\n".join(parts))
    if state.finished:
        (directory / "FINAL_ANALYSIS.md").write_text(state.history[-1].decision.user_message)


async def run_case(directory, rounds):
    backend = AgentsSDKBackend()
    critic = ProposalCritic(backend, SQLiteStore(ROOT / "data" / "live-examples.db"), max_turns=rounds)
    proposal = (directory / "proposal.md").read_text()
    facts = json.loads((directory.parent / "author_facts.json").read_text())[directory.name]
    checkpoint = directory / "session.json"
    if checkpoint.exists():
        from proposal_critic.schemas import ProposalState
        state = ProposalState.model_validate(json.loads(checkpoint.read_text())["state"])
    else:
        state = critic.new_state(proposal)
    # The author is only a test-data generator, with no tools or access to critic instructions.
    client = backend.client
    while not state.finished:
        if state.turn_count == 0:
            user_input = proposal
        elif state.turn_count + 1 >= rounds:
            user_input = "请结束本阶段讨论，综合原方案及所有补充给出客观合理的最终分析。明确保留未解决事项，区分设计修订与已验证事实。"
        else:
            response = await client.chat.completions.create(
                model=backend.model_name,
                messages=[
                    {"role": "system", "content": "你为软件设计审查测试编写模拟用户回答。仅依据原方案和私有事实卡回答当前问题，120–250字；只回答问到的主题，不一次泄露全部事实。允许承认不知道、接受建议或反驳误读。不能捏造测试已通过、具体测量或已实现。不要评价审查者，不输出JSON。"},
                    {"role": "user", "content": json.dumps({"proposal":proposal,"facts":facts,"previous_answers":[t.user_input for t in state.history[1:]],"question":state.history[-1].decision.user_message},ensure_ascii=False)}],
            )
            user_input = response.choices[0].message.content
            if not user_input:
                raise ValueError("模拟用户返回空回答")
        await critic.step(state, user_input, finalize=state.turn_count + 1 >= rounds)
        export(state, directory, backend.model_name)
        print(f"{directory.name}: turn={state.turn_count}, issues={len(state.problems)}, action={state.history[-1].decision.next_action.value}", flush=True)


async def main(args):
    directories = sorted((ROOT / "examples" / "realistic").glob("*/proposal.md"))
    semaphore = asyncio.Semaphore(2)
    async def limited(path):
        async with semaphore:
            try:
                await run_case(path.parent, args.rounds)
            except Exception as exc:
                # Do not print provider error bodies or credentials.
                print(f"{path.parent.name}: FAILED {type(exc).__name__}; completed turns retained", flush=True)
                return False
            return True
    selected = [p for p in directories if (not args.case or p.parent.name == args.case)
                and p.parent.name != args.exclude]
    results = await asyncio.gather(*(limited(p) for p in selected))
    if not all(results):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--case")
    parser.add_argument("--exclude")
    parser.add_argument("--rounds", type=int, default=7)
    asyncio.run(main(parser.parse_args()))
