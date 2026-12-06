from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from proposal_critic.backends import DemoBackend
from proposal_critic.flow import ProposalCritic
from proposal_critic.storage import SQLiteStore

async def run() -> list[dict]:
    cases = json.loads((ROOT / "examples" / "cases.json").read_text(encoding="utf-8"))
    results = []
    critic = ProposalCritic(
        backend=DemoBackend(),
        store=SQLiteStore(ROOT / "data" / "examples.db"),
    )
    for case in cases:
        state = critic.new_state(case["input"])
        decision = await critic.step(state, case["input"])
        passed = (
            decision.next_action.value == case["expected_action"]
            and len(state.problems) == case["expected_problem_count"]
        )
        results.append(
            {
                **case,
                "passed": passed,
                "output": decision.model_dump(mode="json"),
                "problems_after_turn": [p.model_dump(mode="json") for p in state.problems],
            }
        )
    return results


def report(results: list[dict]) -> str:
    lines = [
        "# 5 个演示案例的输出",
        "",
        "> 运行模式：`demo`。这些输出用于验证 pipeline 和提示规则的可观察行为，不代表真实 LLM 效果。",
        "",
    ]
    for item in results:
        output = item["output"]
        lines.extend(
            [
                f"## {item['id']} · {item['title']}",
                "",
                f"**输入**：{item['input']}",
                "",
                f"**预期**：{item['expected']}",
                "",
                f"**动作**：`{output['next_action']}`",
                "",
                f"**输出**：{output['user_message']}",
                "",
                f"**记录问题数**：{len(item['problems_after_turn'])}",
                "",
                f"**流程断言**：{'通过' if item['passed'] else '失败'}",
                "",
            ]
        )
    return "\n".join(lines)


if __name__ == "__main__":
    results = asyncio.run(run())
    output_json = ROOT / "examples" / "results.demo.json"
    output_report = ROOT / "examples" / "REPORT.md"
    output_json.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    output_report.write_text(report(results), encoding="utf-8")
    failed = [item["id"] for item in results if not item["passed"]]
    print(f"wrote {output_json}")
    print(f"wrote {output_report}")
    if failed:
        raise SystemExit(f"failed cases: {', '.join(failed)}")
