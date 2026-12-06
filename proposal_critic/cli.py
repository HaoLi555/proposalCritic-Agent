from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from .backends import create_backend
from .flow import ProposalCritic
from .storage import SQLiteStore
from .progress import run_turn


async def run(args):
    critic = ProposalCritic(backend=create_backend(args.mode), store=SQLiteStore(args.db))
    if args.resume:
        state = critic.store.load(args.resume)
        if state is None:
            raise ValueError('找不到该会话')
        text = None
        if state.history:
            print(state.history[-1].decision.user_message)
    else:
        if args.file:
            proposal = Path(args.file).read_text(encoding='utf-8')
        elif args.text:
            proposal = args.text
        else:
            print('粘贴完整方案，单独输入 /send 提交：')
            lines = []
            while True:
                line = input()
                if line.strip() == '/send':
                    break
                lines.append(line)
            proposal = '\n'.join(lines)
        state = critic.new_state(proposal)
        text = proposal
    print(f'会话 ID：{state.session_id}', file=sys.stderr)
    print('命令：/summary 生成最终分析；/quit 保存退出；/issues 查看问题。', file=sys.stderr)
    try:
        while not state.finished:
            if text is None:
                text = input('\n你> ').strip()
            if text == '/quit':
                break
            if text == '/issues':
                for p in state.problems:
                    print(f'{p.id} [{p.priority.value}/{p.status.value}] {p.issue}')
                text = None
                continue
            if not text:
                text = None
                continue
            final = text == '/summary'
            emitted = ''
            last_tick = -5
            def update(status, elapsed, preview):
                nonlocal emitted, last_tick
                if int(elapsed) - last_tick >= 5:
                    print(f'[{elapsed:.0f}s] {status}', file=sys.stderr, flush=True)
                    last_tick = int(elapsed)
                if not args.json and preview.startswith(emitted) and preview != emitted:
                    print(preview[len(emitted):], end='', flush=True)
                    emitted = preview
            try:
                decision = await run_turn(critic, state, text, update, finalize=final)
            except Exception as exc:
                print(f'\n本轮失败（{type(exc).__name__}），未保存未完成结果。', file=sys.stderr)
                if args.command == 'review':
                    raise SystemExit(1)
                retry = input('输入 /retry 重试本次输入，或输入新的补充（/quit 退出）> ').strip()
                if retry != '/retry':
                    text = retry
                continue
            if args.json:
                print(decision.model_dump_json(indent=2))
            elif not emitted:
                print(decision.user_message)
            elif emitted != decision.user_message:
                print('\n[校验后的完整回复]\n' + decision.user_message)
            else:
                print('\n[本轮完成，已保存]')
            if args.command == 'review':
                break
            text = None
    finally:
        client = getattr(critic.backend, 'client', None)
        if client:
            await client.close()


def main():
    parser = argparse.ArgumentParser(description='ProposalCritic 多轮方案审查')
    sub = parser.add_subparsers(dest='command', required=True)
    for command in ['review', 'chat']:
        p = sub.add_parser(command)
        p.add_argument('--mode', choices=['sdk', 'demo'], default='sdk', help=argparse.SUPPRESS)
        p.add_argument('--db', default='data/proposal_critic.db')
        p.add_argument('--json', action='store_true', help='输出结构化 JSON，禁用文本流')
        group = p.add_mutually_exclusive_group(required=command == 'review')
        group.add_argument('--text')
        group.add_argument('--file')
        group.add_argument('--resume', help='恢复会话 ID')
    args = parser.parse_args()
    try:
        asyncio.run(run(args))
    except (KeyboardInterrupt, EOFError):
        print('\n已退出，已完成轮次保存在数据库中。', file=sys.stderr)


if __name__ == "__main__":
    main()
