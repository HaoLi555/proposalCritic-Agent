"""Summarize observed run structure; these counts are not semantic scores."""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "examples" / "realistic"


def main():
    rows = []
    text = ["# 完整方案多轮 API 运行记录", "",
            "模型输出来自实际 API。用户为基于预先编写事实卡的模拟用户，不是真实使用证据。以下仅统计交互结构；不把问题数量或结束状态当作客观性评分。", "",
            "| 案例 | Agent 轮数 | 独立讨论的问题数 | 问题总数 | 最终分析 | 状态分布 |",
            "| --- | ---: | ---: | ---: | --- | --- |"]
    for p in sorted(ROOT.glob("*/session.json")):
        data = json.loads(p.read_text())
        state = data["state"]
        counts = Counter(x["status"] for x in state["problems"])
        focus = {t["decision"]["focus_problem_id"] for t in state["history"] if t["decision"]["focus_problem_id"]}
        complete = state["finished"] and state["history"][-1]["decision"]["next_action"] == "SUMMARIZE"
        rows.append({"case":p.parent.name,"turns":state["turn_count"],"discussed":len(focus),
                     "issues":len(state["problems"]),"complete":complete,"statuses":dict(counts)})
        name=p.parent.name
        text.append(f"| [{name}]({name}/TRANSCRIPT.md) | {state['turn_count']} | {len(focus)} | {len(state['problems'])} | {'[已生成]('+name+'/FINAL_ANALYSIS.md)' if complete else '未完成'} | {dict(counts)} |")
    text += ["", "每个案例保留完整输入、逐轮回答、问题状态变化和原始结构化 JSON。人工质性评价见 EVALUATION.md。"]
    (ROOT / "REPORT.md").write_text("\n".join(text))
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
