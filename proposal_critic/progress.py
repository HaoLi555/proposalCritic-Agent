"""Observable execution and safe previews of structured output."""
import asyncio
import json
import os
import time


def message_preview(buffer):
    decoder = json.JSONDecoder()
    buffer = buffer.lstrip()
    if not buffer.startswith('{'):
        return ''
    pos = 1
    while pos < len(buffer):
        while pos < len(buffer) and buffer[pos] in ' \n\r\t,':
            pos += 1
        try:
            key, pos = decoder.raw_decode(buffer, pos)
        except ValueError:
            return ''
        while pos < len(buffer) and buffer[pos].isspace():
            pos += 1
        if pos >= len(buffer) or buffer[pos] != ':':
            return ''
        pos += 1
        while pos < len(buffer) and buffer[pos].isspace():
            pos += 1
        if key == 'user_message':
            if pos >= len(buffer) or buffer[pos] != '"':
                return ''
            try:
                value, _ = decoder.raw_decode(buffer, pos)
                return value if isinstance(value, str) else ''
            except ValueError:
                partial = buffer[pos + 1:]
                for trim in range(min(6, len(partial)) + 1):
                    candidate = partial[:-trim] if trim else partial
                    try:
                        value = json.loads('"' + candidate + '"')
                        if value and 0xD800 <= ord(value[-1]) <= 0xDBFF:
                            value = value[:-1]
                        return value
                    except ValueError:
                        continue
                return ''
        try:
            _, pos = decoder.raw_decode(buffer, pos)
        except ValueError:
            return ''
    return ''


async def run_turn(critic, state, text, notify, *, finalize=False, timeout=None, plan=False):
    started = time.monotonic()
    timeout = timeout if timeout is not None else float(os.getenv('PROPOSAL_CRITIC_TIMEOUT', '300'))
    status = '正在准备最终分析' if finalize else '正在读取方案和讨论记录'
    if plan:
        status = '正在准备可交接的方案草稿'
    preview = ''
    def emit(kind, value):
        nonlocal status, preview
        if kind == 'status':
            status = value
        elif kind == 'message':
            preview = value
        notify(status, time.monotonic() - started, preview)
    previous = getattr(critic.backend, 'on_progress', None)
    critic.backend.on_progress = emit
    task = None
    try:
        emit('status', status)
        task = asyncio.create_task(critic.prepare_plan(state) if plan else critic.step(state, text, finalize=finalize))
        while True:
            remaining = timeout - (time.monotonic() - started)
            if remaining <= 0:
                raise TimeoutError(f'本轮超过 {timeout:g} 秒，未提交本轮结果。请重试。')
            done, _ = await asyncio.wait({task}, timeout=min(1, remaining))
            if done:
                result = task.result()
                emit('status', '审查完成，已保存')
                return result
            notify(status, time.monotonic() - started, preview)
    finally:
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        critic.backend.on_progress = previous
