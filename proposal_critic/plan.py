"""Export a reviewed draft only on an explicit user save command."""
from pathlib import Path
import re

from .schemas import ProblemStatus


def append_review_record(markdown, state):
    # Lifecycle labels belong to the UI, not to model-authored document titles.
    first, separator, rest = markdown.partition('\n')
    first = re.sub(r'[（(]待用户确认[）)]', '', first).replace('交接方案草稿', '交接方案').rstrip()
    markdown = first + separator + rest
    lines = [markdown.rstrip(), '', '## 交接记录', '',
             f'- 来源会话：`{state.session_id}`；依据截至第 {state.turn_count} 轮的讨论。',
             '- 用户确认的是方案设计；本文不代表实现完成、测试通过或授权下一个 Agent 自动执行。',
             '- 后续执行者须核对下面的未关闭事项，不得因导出文件就视为风险已消除。', '',
             '### 尚未关闭的问题（直接取自会话状态）', '']
    pending = [p for p in state.problems if p.status not in (ProblemStatus.RESOLVED, ProblemStatus.WITHDRAWN)]
    for p in pending:
        lines += [f'- **{p.id} · {p.status.value} · {p.priority.value}**：{p.issue}',
                  f'  当前记录：{p.status_reason}', f'  验收/解决条件：{p.resolution_criteria}']
    if not pending:
        lines.append('当前清单没有未关闭事项；这不等于已完成独立审计。')
    return '\n'.join(lines) + '\n'


def saved_plan_content(state):
    first, separator, rest = state.plan_markdown.partition('\n')
    return first + '\n\n> 保存状态：用户已确认保存此方案；实现与测试仍须按验收清单完成。\n' + separator + rest


def save_plan(state, workspace, name='PLAN.md'):
    if not state.plan_markdown or state.plan_source_turn != state.turn_count:
        raise ValueError('请先使用 /plan 生成当前轮次的方案草稿，阅读后再保存。')
    root = Path(workspace).expanduser().resolve()
    filename = Path(name)
    if filename.name != name or filename.suffix.lower() != '.md' or name.startswith('.'):
        raise ValueError('仅支持工作目录中的 Markdown 文件名，例如 PLAN.md 或 PLAN-v2.md。')
    destination = root / filename
    # Exclusive creation also refuses existing symlinks and prevents overwrite races.
    try:
        with destination.open('x', encoding='utf-8') as stream:
            stream.write(saved_plan_content(state))
    except FileExistsError:
        raise ValueError(f'{name} 已存在，未覆盖。可使用 /save PLAN-v2.md 保存新版本。') from None
    return destination
