from __future__ import annotations

import argparse
import asyncio
import contextlib
import os
import sys
from pathlib import Path

from .backends import create_backend
from .config import database_path, load_config, save_config, workspace_path
from .flow import ProposalCritic
from .local_files import LocalFiles
from .progress import run_turn
from .storage import SQLiteStore
from .terminal import Terminal
from .web import launch_web, stop_web
from .plan import save_plan


HELP = '''/read 路径   读取本地文本、代码或 PDF（路径可含空格）
/files       列出当前工作目录可读取的文件
/web         打开网页继续当前会话，返回终端后自动重载
/issues      查看问题清单
/summary     结束讨论并生成最终分析
/plan        整理已确认的选择，预览交接方案草稿
/save [文件名] 确认草稿并保存为 PLAN.md（不覆盖已有文件）
/continue    在阶段总结后继续修改方案
/sessions    列出已保存会话
/resume ID   恢复会话
/new         开始新讨论
/retry       重试上次失败的输入
/quit        保存退出（Ctrl+D 同样退出）
支持多行粘贴；终端较旧时可先 /paste，再粘贴，以 /send 结束。
读取内容会发送给模型；支持的文件格式与大小限制见 README。'''


def configure():
    from rich.console import Console
    from rich.prompt import Prompt
    console = Console()
    console.print('配置 ProposalCritic（密钥隐藏输入，仅保存到当前用户配置文件）')
    kind = Prompt.ask('服务 [1] OpenAI  [2] OpenAI 兼容服务', choices=['1', '2'], default='1')
    key = Prompt.ask('API Key', password=True).strip()
    if not key:
        raise ValueError('API Key 不能为空')
    config = {'api_key': key}
    if kind == '2':
        url = Prompt.ask('API Base URL（通常以 /v1 结尾）').strip()
        if not url.startswith(('https://', 'http://')):
            raise ValueError('请输入完整 http(s) API 地址')
        model = Prompt.ask('服务提供的模型名称').strip()
        if not model:
            raise ValueError('模型名称不能为空')
        config.update(api_url=url, model=model)
    else:
        config['model'] = 'gpt-5-mini'
    path = save_config(config)
    console.print(f'配置已保存：{path}', markup=False)
    console.print('配置优先级：环境变量 > 用户配置 > 源码目录原有 config.json。')


async def run(args):
    workspace = Path(args.workspace).expanduser().resolve()
    files = LocalFiles(workspace)
    os.environ['PROPOSAL_CRITIC_WORKSPACE'] = str(workspace)
    db = Path(args.db).expanduser().resolve() if args.db else database_path(workspace)
    ui = Terminal(plain=args.plain or args.json, workspace=workspace)
    if args.mode == 'sdk' and not load_config().get('api_key'):
        if not sys.stdin.isatty() or args.json:
            raise ValueError('请先运行 proposal-critic config，或设置 OPENAI_API_KEY')
        configure()
    backend = create_backend(args.mode)
    critic = ProposalCritic(backend=backend, store=SQLiteStore(db))
    state = None
    text = None
    failed = None
    ui.banner(workspace, getattr(backend, 'model_name', 'demo'))
    try:
        if args.resume:
            state = critic.store.load(args.resume)
            if state is None:
                raise ValueError('找不到该会话；请检查工作目录或 --db')
            if state.history and not args.json:
                ui.reply(state.history[-1].decision.user_message)
        elif args.file:
            text = files.read(args.file)
        elif args.text:
            text = args.text
        while True:
            if text is None:
                try:
                    text = await ui.ask()
                except KeyboardInterrupt:
                    ui.note('输入已取消；Ctrl+D 或 /quit 退出。')
                    continue
            if not text:
                text = None
                continue
            command, _, argument = text.partition(' ')
            if command == '/quit':
                break
            if command == '/help':
                ui.note(HELP)
                text = None
                continue
            if command == '/files':
                ui.note('\n'.join(files.list()) or '没有可读取文件')
                text = None
                continue
            if command == '/paste':
                ui.note('粘贴多行正文，单独输入 /send 提交：')
                lines = []
                while (line := input()) != '/send':
                    lines.append(line)
                text = '\n'.join(lines)
                continue
            if command == '/new':
                state, failed, text = None, None, None
                ui.note('已开始新讨论。')
                continue
            if command == '/sessions':
                for saved in critic.store.list_sessions():
                    ui.note(f'{saved.session_id} · {saved.turn_count} 轮 · {saved.proposal[:60].replace(chr(10), " ")}')
                text = None
                continue
            if command == '/resume':
                loaded = critic.store.load(argument.strip())
                if loaded:
                    state, failed = loaded, None
                    if state.history:
                        ui.reply(state.history[-1].decision.user_message)
                else:
                    ui.note('找不到会话，使用 /sessions 查看完整 ID。')
                text = None
                continue
            if command == '/web':
                process = None
                try:
                    ui.note('正在启动 Web…')
                    process, url = launch_web(workspace, db, state.session_id if state else None,
                                              args.port, not args.no_browser)
                    ui.note(f'Web：{url}\n现在可在网页继续；终端按 Enter 返回并关闭本次 Web 服务。远程服务器需转发此端口。')
                    await ui.ask()
                except (OSError, RuntimeError) as exc:
                    ui.note(str(exc))
                finally:
                    stop_web(process)
                    if process and process.handoff_path.exists():
                        handoff = critic.store.load(process.handoff_path.read_text().strip())
                        if handoff:
                            state = handoff
                        process.handoff_path.unlink()
                    if state:
                        state = critic.store.load(state.session_id)
                        if state.history:
                            ui.reply(state.history[-1].decision.user_message)
                text = None
                continue
            if command == '/issues':
                ui.issues(state) if state else ui.note('请先开始讨论。')
                text = None
                continue
            if command == '/save':
                try:
                    if state is None:
                        raise ValueError('请先讨论方案并使用 /plan 生成草稿。')
                    state = critic.store.load(state.session_id)
                    path = save_plan(state, workspace, argument.strip() or 'PLAN.md')
                    ui.note(f'已按你的确认保存：{path}\n可交给后续开发 Agent 或人工审核；待验证项已保留。')
                except (OSError, ValueError) as exc:
                    ui.note(str(exc))
                text = None
                continue
            if command == '/continue':
                try:
                    if state is None:
                        raise ValueError('请先开始讨论。')
                    critic.reopen(state)
                    ui.note('已恢复讨论；修改后请重新生成方案草稿。')
                except ValueError as exc:
                    ui.note(str(exc))
                text = None
                continue
            if command == '/read':
                try:
                    text = files.read(argument.strip().strip('\"\''))
                except (OSError, ValueError, UnicodeError) as exc:
                    ui.note(str(exc))
                    text = None
                    continue
            elif command == '/retry':
                text = failed
                if not text:
                    ui.note('没有失败的输入。')
                    continue
            elif command.startswith('/') and command not in ('/summary', '/plan'):
                ui.note('未知命令，输入 /help 查看。')
                text = None
                continue
            final = text == '/summary'
            plan = text == '/plan'
            if state and state.finished and not plan:
                ui.note('本阶段已总结；/continue 继续修改，/plan 整理交接方案，/new 新建讨论。')
                text = None
                continue
            if not state:
                if final or plan:
                    ui.note('请先输入想法或读取文件。')
                    text = None
                    continue
                state = critic.new_state(text)
                ui.note(f'会话 {state.session_id}')
            state = critic.store.load(state.session_id)
            emitted = ''
            last_tick = -5
            live = ui.live() if ui.pretty else contextlib.nullcontext()
            with live as display:
                def update(status, elapsed, preview):
                    nonlocal emitted, last_tick
                    if ui.pretty:
                        display.update(ui.progress(status, elapsed, preview))
                    else:
                        if int(elapsed) - last_tick >= 5:
                            ui.note(f'[{elapsed:.0f}s] {status}')
                            last_tick = int(elapsed)
                        if not args.json and preview.startswith(emitted) and preview != emitted:
                            print(preview[len(emitted):], end='', flush=True)
                            emitted = preview
                try:
                    decision = await run_turn(critic, state, text, update, finalize=final, plan=plan)
                except Exception as exc:
                    failed = text
                    ui.note(f'本轮失败（{type(exc).__name__}），未保存未完成结果。/retry 重试，/quit 退出。')
                    if args.command == 'review':
                        raise SystemExit(1)
                    text = None
                    continue
            failed = None
            if args.json:
                print(decision.model_dump_json(indent=2))
            elif ui.pretty or not emitted:
                ui.reply(decision.user_message)
            elif decision.user_message.startswith(emitted):
                print(decision.user_message[len(emitted):])
            else:
                ui.reply('\n校验后的回复：\n' + decision.user_message)
            if plan:
                ui.note('方案草稿已生成。请阅读后输入 /save 确认保存为 PLAN.md；需要修改时可继续补充。')
            else:
                ui.note(f'{"研究探索" if state.workflow.value == "explore" else "方案审查"} · 第 {state.turn_count} 轮 · 已保存')
            if args.command == 'review':
                break
            text = None
    finally:
        client = getattr(backend, 'client', None)
        if client:
            await client.close()


def main():
    parser = argparse.ArgumentParser(description='ProposalCritic · 研究探索与方案审查；无参数直接开始对话')
    sub = parser.add_subparsers(dest='command')
    sub.add_parser('config', help='配置模型服务与 API Key')
    web = sub.add_parser('web', help='启动 Web，Ctrl+C 停止')
    web.add_argument('--workspace', default=str(workspace_path()))
    web.add_argument('--db')
    web.add_argument('--resume')
    web.add_argument('--port', type=int, default=8501)
    web.add_argument('--no-browser', action='store_true')
    for command in ['review', 'chat']:
        p = sub.add_parser(command, help='单轮分析' if command == 'review' else '交互式讨论（默认）')
        p.add_argument('--mode', choices=['sdk', 'demo'], default='sdk', help=argparse.SUPPRESS)
        p.add_argument('--workspace', default=str(workspace_path()), help='允许读取文件的工作目录')
        p.add_argument('--db', help='会话数据库路径，默认按工作目录隔离')
        p.add_argument('--json', action='store_true', help='输出结构化 JSON')
        p.add_argument('--plain', action='store_true', help='禁用终端装饰')
        p.add_argument('--port', type=int, default=0, help='/web 使用的端口，默认自动选择')
        p.add_argument('--no-browser', action='store_true')
        group = p.add_mutually_exclusive_group(required=command == 'review')
        group.add_argument('--text')
        group.add_argument('--file')
        group.add_argument('--resume', help='恢复完整会话 ID')
    argv = sys.argv[1:]
    if not argv or (argv[0].startswith('-') and argv[0] not in ['--help', '-h']):
        argv = ['chat'] + argv
    args = parser.parse_args(argv)
    try:
        if args.command == 'config':
            configure()
        elif args.command == 'web':
            workspace = Path(args.workspace).expanduser().resolve()
            LocalFiles(workspace)
            os.environ['PROPOSAL_CRITIC_WORKSPACE'] = str(workspace)
            if not load_config().get('api_key'):
                if sys.stdin.isatty():
                    configure()
                else:
                    raise ValueError('请先运行 proposal-critic config')
            process, url = launch_web(workspace, args.db or database_path(workspace), args.resume, args.port, not args.no_browser)
            print(f'Web：{url} · Ctrl+C 停止', flush=True)
            try:
                process.wait()
            finally:
                stop_web(process)
                process.handoff_path.unlink(missing_ok=True)
        else:
            asyncio.run(run(args))
    except (KeyboardInterrupt, EOFError):
        print('\n已退出，完成的轮次已保存。', file=sys.stderr)
    except (OSError, ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
