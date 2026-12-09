"""Read-only, bounded access to the explicitly selected workspace."""
import os
from pathlib import Path

from .config import config_path, SOURCE_ROOT


TEXT_EXTENSIONS = {'.md', '.txt', '.rst', '.py', '.json', '.yaml', '.yml', '.toml',
                   '.csv', '.tex', '.js', '.ts', '.tsx', '.jsx', '.html', '.css', '.sql', '.log'}
SKIP_DIRS = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', 'dist', 'build'}
MAX_CHARS = 40000


class LocalFiles:
    def __init__(self, workspace):
        self.root = Path(workspace).expanduser().resolve()
        if not self.root.is_dir():
            raise ValueError('工作目录不存在')

    def resolve(self, name):
        path = (self.root / Path(name).expanduser()).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError('文件不在当前工作目录内；请通过 --workspace 指定其父目录')
        relative = path.relative_to(self.root)
        if any(p.startswith('.') or p in SKIP_DIRS for p in relative.parts):
            raise ValueError('不读取隐藏文件、依赖或数据目录')
        if path in {config_path().resolve(), (SOURCE_ROOT / 'config.json').resolve()} or path.name.lower() in {
            'config.json', 'credentials.json', 'secrets.json', 'id_rsa', 'id_ed25519'}:
            raise ValueError('不读取凭据配置文件')
        if path.suffix.lower() not in TEXT_EXTENSIONS | {'.pdf'}:
            raise ValueError('支持文本、Markdown、常见代码文件和带文字层的 PDF')
        return path

    def read(self, name):
        path = self.resolve(name)
        limit = 10_000_000 if path.suffix.lower() == '.pdf' else 200_000
        if path.stat().st_size > limit:
            raise ValueError('文件过大，请拆分为较小的文档')
        if path.suffix.lower() == '.pdf':
            from pypdf import PdfReader
            reader = PdfReader(path)
            if len(reader.pages) > 60:
                raise ValueError('PDF 超过 60 页，请先拆分')
            content = '\n'.join(page.extract_text() or '' for page in reader.pages)
        else:
            content = path.read_text(encoding='utf-8-sig')
        if not content.strip() or '\x00' in content:
            raise ValueError('没有可读取的文本；扫描 PDF 暂不支持 OCR')
        if len(content) > MAX_CHARS:
            raise ValueError('文件正文超过 40000 字符，请拆分；不会静默截断')
        return f'本地文件：{path.relative_to(self.root)}\n<file_content>\n{content}\n</file_content>'

    def list(self):
        found = []
        for directory, dirs, files in os.walk(self.root, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d not in SKIP_DIRS
                             and not (Path(directory) / d).is_symlink())
            for name in sorted(files):
                path = Path(directory) / name
                try:
                    self.resolve(path)
                except ValueError:
                    continue
                found.append(str(path.relative_to(self.root)))
                if len(found) >= 200:
                    return found
        return found

    def tools(self, state, emit):
        from agents import function_tool

        @function_tool
        def list_local_files() -> str:
            """List up to 200 readable file paths in the user's selected workspace."""
            emit('status', '正在查看工作目录中的文件')
            return '\n'.join(self.list()) or '没有找到支持的文件'

        @function_tool
        def read_local_file(path: str) -> str:
            """Read a user-relevant UTF-8 text/code file or text-layer PDF in the workspace."""
            emit('status', f'正在读取本地文件：{path}')
            try:
                content = self.read(path)
                key = str(self.resolve(path).relative_to(self.root))
                size = sum(len(v) for k, v in state.local_files.items() if k != key)
                if size + len(content) > 120000:
                    return '本会话文件内容已达上限，请开始新会话或缩小阅读范围'
                state.local_files[key] = content
                return content
            except (ValueError, OSError, UnicodeError) as exc:
                return f'读取失败：{exc}'

        return [list_local_files, read_local_file]
