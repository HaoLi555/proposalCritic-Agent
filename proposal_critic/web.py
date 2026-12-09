"""Launch the bundled UI on loopback, carrying the workspace and session."""
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from uuid import uuid4
from pathlib import Path

from .config import data_dir


def launch_web(workspace, db, session_id=None, port=0, open_browser=True):
    workspace = Path(workspace).resolve()
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', port))
        port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    env = os.environ.copy()
    env.update(PROPOSAL_CRITIC_WORKSPACE=str(workspace), PROPOSAL_CRITIC_DB=str(Path(db).resolve()))
    env['PROPOSAL_CRITIC_SESSION'] = session_id or ''
    directory = data_dir(workspace)
    directory.mkdir(parents=True, exist_ok=True)
    log_path = directory / f'web-{port}.log'
    handoff_path = directory / f'handoff-{uuid4().hex}'
    env['PROPOSAL_CRITIC_HANDOFF'] = str(handoff_path)
    with log_path.open('w') as log:
        process = subprocess.Popen(
            [sys.executable, '-m', 'streamlit', 'run', str(Path(__file__).with_name('web_app.py')),
             '--server.address', '127.0.0.1', '--server.port', str(port),
             '--server.headless', 'true', '--browser.gatherUsageStats', 'false'],
            cwd=workspace, env=env, stdout=log, stderr=subprocess.STDOUT)
    process.handoff_path = handoff_path
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError(f'Web 启动失败，日志：{log_path}')
            try:
                with urllib.request.urlopen(url + '/_stcore/health', timeout=.3) as response:
                    if response.status == 200:
                        if open_browser:
                            webbrowser.open(url)
                        return process, url
            except OSError:
                pass
            time.sleep(.1)
        raise TimeoutError(f'Web 启动超时，日志：{log_path}')
    except BaseException:
        stop_web(process)
        handoff_path.unlink(missing_ok=True)
        raise


def stop_web(process):
    if process and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
