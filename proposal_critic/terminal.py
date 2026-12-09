"""Small terminal presentation layer, with a plain mode for pipes and JSON."""
import sys

from rich.console import Console, Group
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.spinner import Spinner
from rich.table import Table
from rich.text import Text


class Terminal:
    def __init__(self, plain=False, workspace=None):
        self.console = Console(highlight=False)
        self.pretty = self.console.is_terminal and sys.stdin.isatty() and not plain
        self.session = None
        if self.pretty:
            from prompt_toolkit import PromptSession
            from prompt_toolkit.completion import Completer, Completion, PathCompleter
            from prompt_toolkit.history import InMemoryHistory
            from prompt_toolkit.styles import Style
            commands = ['/read ', '/files', '/web', '/help', '/issues', '/summary',
                        '/sessions', '/resume ', '/new', '/retry', '/quit', '/paste', '/plan', '/save', '/continue']
            class CommandCompleter(Completer):
                def get_completions(self, document, complete_event):
                    text = document.text_before_cursor
                    if text.startswith('/read '):
                        from prompt_toolkit.document import Document
                        yield from PathCompleter(expanduser=True, get_paths=lambda: [str(workspace or '.')]).get_completions(Document(text[6:]), complete_event)
                    elif text.startswith('/'):
                        for command in commands:
                            if command.startswith(text):
                                yield Completion(command, start_position=-len(text))
            self.session = PromptSession(history=InMemoryHistory(), completer=CommandCompleter(),
                reserve_space_for_menu=3, style=Style.from_dict({'prompt': '#67d8ef bold'}))

    async def ask(self):
        if self.session:
            return (await self.session.prompt_async([('class:prompt', '❯ ')],
                multiline=False, bottom_toolbar=' Enter 发送 · Tab 补全 · ↑ 历史 · /help 命令 · Ctrl+D 退出')).strip()
        return input('你> ').strip()

    def banner(self, workspace, model):
        body = Text('ProposalCritic  /  从想法到可验证的方案\n', style='bold cyan')
        body.append(f'工作目录  {workspace}\n模型      {model}\n', style='dim')
        body.append('直接描述想法，或输入 /read proposal.md\n/help 查看命令 · /web 打开网页')
        if self.pretty:
            self.console.print(Panel(body, border_style='cyan', padding=(1, 2)))
        else:
            print(body.plain, file=sys.stderr)
        self.note('按需读取本地文件，正文会发送给配置的模型；仅当前工作目录可读。')

    def note(self, message):
        if self.pretty:
            self.console.print(Text(message, style='dim'))
        else:
            print(message, file=sys.stderr)

    def reply(self, message):
        if self.pretty:
            self.console.print(Panel(Markdown(message), title='ProposalCritic', border_style='cyan'))
        else:
            print(message)

    def issues(self, state):
        table = Table('ID', '优先级 / 状态', '问题', box=None)
        for p in state.problems:
            table.add_row(p.id, f'{p.priority.value} / {p.status.value}', p.issue)
        self.console.print(table if state.problems else Text('尚无问题记录；探索阶段会先形成草案。'))

    def live(self):
        return Live(console=self.console, transient=True, refresh_per_second=8)

    @staticmethod
    def progress(status, elapsed, preview):
        blocks = [Spinner('dots', text=Text(f'{status} · {elapsed:.0f}s', style='cyan'))]
        if preview:
            blocks.append(Panel(Markdown(preview[-6000:]), subtitle='生成中 · 完成校验后保存', border_style='dim'))
        return Group(*blocks)
