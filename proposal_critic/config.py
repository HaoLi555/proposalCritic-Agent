"""User configuration and workspace-specific state; independent of installation path."""
import hashlib
import json
import os
from pathlib import Path

from dotenv import load_dotenv


SOURCE_ROOT = Path(__file__).resolve().parent.parent


def config_path():
    return Path(os.getenv('XDG_CONFIG_HOME', str(Path.home() / '.config'))) / 'proposal-critic/config.json'


def workspace_path():
    return Path(os.getenv('PROPOSAL_CRITIC_WORKSPACE', os.getcwd())).expanduser().resolve()


def data_dir(workspace=None):
    workspace = Path(workspace or workspace_path()).resolve()
    key = hashlib.sha256(str(workspace).encode()).hexdigest()[:16]
    base = Path(os.getenv('XDG_DATA_HOME', str(Path.home() / '.local/share')))
    return base / 'proposal-critic' / key


def database_path(workspace=None):
    if os.getenv('PROPOSAL_CRITIC_DB'):
        return Path(os.environ['PROPOSAL_CRITIC_DB']).expanduser().resolve()
    workspace = Path(workspace or workspace_path()).resolve()
    legacy = workspace / 'data/proposal_critic.db'
    if workspace == SOURCE_ROOT and legacy.exists():
        return legacy
    return data_dir(workspace) / 'sessions.db'


def load_config():
    # Keep the existing checkout's config compatible, without reading arbitrary
    # config.json files in the user's working directory.
    load_dotenv(SOURCE_ROOT / '.env')
    result = {}
    paths = []
    if (SOURCE_ROOT / 'pyproject.toml').exists():
        paths.append(SOURCE_ROOT / 'config.json')
    paths.append(config_path())
    for path in paths:
        if path.exists():
            try:
                profile = json.loads(path.read_text(encoding='utf-8'))
                if not isinstance(profile, dict):
                    raise ValueError('配置应为对象')
                result = profile
            except (ValueError, TypeError):
                raise ValueError(f'配置格式错误：{path}') from None
    for field, env in [('api_key', 'OPENAI_API_KEY'), ('api_url', 'OPENAI_BASE_URL'),
                       ('model', 'PROPOSAL_CRITIC_MODEL')]:
        if os.getenv(env):
            result[field] = os.environ[env]
    result.setdefault('model', 'gpt-5-mini')
    return result


def save_config(config):
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    if hasattr(os, 'fchmod'):
        os.fchmod(fd, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as stream:
        json.dump(config, stream, ensure_ascii=False, indent=2)
    return path
