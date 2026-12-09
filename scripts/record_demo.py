"""Record a real PTY and Streamlit browser with Playwright; commands via localhost.

Recording-only dependencies: playwright, websockets. Install xterm.js and xterm.css
in --assets. Run in a separate environment; the product has no recording dependency.
"""
import argparse
import asyncio
import codecs
import fcntl
import json
import os
import pty
import re
import signal
import struct
import subprocess
import sys
import termios
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.async_api import async_playwright
from websockets.asyncio.server import serve


HTML = r'''<!doctype html><html><meta charset="utf-8">
<link rel="stylesheet" href="/xterm.css"><style>
*{box-sizing:border-box}body{margin:0;background:#0b1020;color:#edf1ff;font-family:"Noto Sans CJK SC",sans-serif;padding:24px 34px}
header{height:80px;display:flex;align-items:center;justify-content:space-between}h1{margin:0;font-size:25px;font-weight:600}small{color:#9aa9c6;font-size:15px}
#stage{font-size:17px;color:#73dfdb}.card{border:1px solid #31405d;background:#121a2b;border-radius:14px;overflow:hidden}
.bar{height:40px;background:#1a253b;display:flex;align-items:center;padding:0 18px;gap:8px;color:#aab6ce;font-size:13px}
i{width:10px;height:10px;border-radius:50%;background:#fa6c75}i:nth-child(2){background:#f6c86b}i:nth-child(3){background:#6bd3a1}
#terminal{padding:16px 18px 12px}footer{padding-top:16px;color:#9aa9c6;font-size:15px}
</style><header><div><h1>ProposalCritic</h1><small>本地方案 · 多轮讨论 · 终端与 Web</small></div><div id="stage">01 / 启动 Agent</div></header>
<div class="card"><div class="bar"><i></i><i></i><i></i><span style="margin-left:12px">真实终端 · DeepSeek API</span></div><div id="terminal"></div></div>
<footer>真实操作与模型回复 · 用户输入为演示场景 · 完整记录随视频保留</footer>
<script src="/xterm.js"></script><script>
const term = new Terminal({cols:116,rows:34,fontSize:18,lineHeight:1.15,fontFamily:'"DejaVu Sans Mono", "Noto Sans Mono CJK SC", monospace',cursorBlink:true,scrollback:10000,theme:{background:'#121a2b',foreground:'#e1e8f5',cyan:'#70d8e0',brightCyan:'#9ce5eb',green:'#82d6b1'}});
term.open(document.getElementById('terminal'));
const ws = new WebSocket('ws://127.0.0.1:WS_PORT');
ws.onmessage=e=>term.write(e.data); term.onData(d=>ws.send(d));
window.sendLine=t=>{term.paste(t);ws.send('\r');};
window.term=term;window.ready=false;ws.onopen=()=>{window.ready=true;term.focus()};
</script></html>'''


async def main(args):
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    assets = Path(args.assets).resolve()
    workspace = Path(args.workspace).resolve()
    db = Path(args.db).resolve() if args.db else out / 'session.db'
    if db.exists() and not args.resume:
        raise ValueError('Use a new output directory to preserve earlier takes')
    loop = asyncio.get_running_loop()
    commands = asyncio.Queue()
    started = time.monotonic()
    events = []
    raw_text = []
    clients = set()
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH',34,116,0,0))
    env = os.environ.copy()
    env.update(TERM='xterm-256color', COLORTERM='truecolor', COLUMNS='116', LINES='34', PYTHONUNBUFFERED='1')
    env.pop('NO_COLOR', None)
    process = None
    decoder = codecs.getincrementaldecoder('utf-8')('replace')
    raw = (out / 'terminal.jsonl').open('w')

    def mark(kind, **data):
        event = {'time':round(time.monotonic()-started,3),'kind':kind,**data}
        events.append(event)
        (out/'events.json').write_text(json.dumps(events,ensure_ascii=False,indent=2))
        print(json.dumps(event,ensure_ascii=False),flush=True)

    async def broadcast(text):
        for client in list(clients):
            try:
                await client.send(text)
            except Exception:
                clients.discard(client)

    def read_pty():
        try:
            data=os.read(master,65536)
        except OSError:
            loop.remove_reader(master)
            return
        text=decoder.decode(data)
        raw_text.append(text)
        raw.write(json.dumps([round(time.monotonic()-started,3),text],ensure_ascii=False)+'\n')
        raw.flush()
        asyncio.create_task(broadcast(text))

    async def socket_handler(ws):
        clients.add(ws)
        if raw_text:
            await ws.send(''.join(raw_text))
        try:
            async for data in ws:
                os.write(master,data.encode())
        finally:
            clients.discard(ws)

    class Handler(SimpleHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_POST(self):
            data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            loop.call_soon_threadsafe(commands.put_nowait,data)
            self.send_response(200);self.end_headers();self.wfile.write(b'queued')

    http = ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(assets)))
    threading.Thread(target=http.serve_forever,daemon=True).start()
    async with serve(socket_handler,'127.0.0.1',0) as websocket:
        ws_port=websocket.sockets[0].getsockname()[1]
        (assets/'index.html').write_text(HTML.replace('WS_PORT',str(ws_port)))
        control=f'http://127.0.0.1:{http.server_port}'
        (out/'control.json').write_text(json.dumps({'url':control,'db':str(db)}))
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(headless=True,executable_path=args.chromium,args=['--no-sandbox'])
            context=await browser.new_context(viewport={'width':1440,'height':1000},device_scale_factor=1,
                record_video_dir=str(out/'raw'),record_video_size={'width':1440,'height':1000},locale='zh-CN')
            started=time.monotonic()
            page=await context.new_page()
            page.on('pageerror',lambda error:print('Page error: '+str(error),flush=True))
            page.on('console',lambda message:print('Browser: '+message.text,flush=True) if message.type=='error' else None)
            await page.goto(control)
            await page.wait_for_function('window.ready === true',timeout=10000)
            mark('recording_started',control=control)
            cli=['proposal-critic','--workspace',str(workspace),'--db',str(db),'--no-browser']
            if args.resume:
                cli.extend(['--resume',args.resume])
            process=subprocess.Popen(cli,
                stdin=slave,stdout=slave,stderr=slave,cwd=workspace,env=env,start_new_session=True)
            os.close(slave)
            loop.add_reader(master,read_pty)
            terminal_url=control
            try:
                while True:
                    try:
                        cmd=await asyncio.wait_for(commands.get(),timeout=max(1,args.duration-(time.monotonic()-started)))
                    except TimeoutError:
                        mark('recording_time_limit')
                        break
                    action=cmd['action']
                    try:
                        if action=='input':
                            if cmd.get('stage'):
                                await page.evaluate('(s)=>document.querySelector("#stage").textContent=s',cmd['stage'])
                            mark('input',text=cmd['text'])
                            await page.evaluate('(t)=>window.sendLine(t)',cmd['text'])
                        elif action=='mark':
                            mark(cmd['kind'],**cmd.get('data',{}))
                        elif action=='screenshot':
                            await page.screenshot(path=str(out/cmd.get('name','screen.png')))
                            mark('screenshot',file=cmd.get('name','screen.png'))
                        elif action=='scroll_terminal':
                            await page.evaluate('(n)=>window.term.scrollLines(n)',cmd.get('lines',-10))
                        elif action=='web':
                            urls=re.findall(r'http://127\.0\.0\.1:\d+',''.join(raw_text))
                            if not urls:
                                raise ValueError('No /web URL found')
                            await page.goto(urls[-1])
                            await page.get_by_role('heading',name='ProposalCritic',exact=True).wait_for(timeout=30000)
                            await page.get_by_role('heading',name='当前讨论',exact=True).wait_for(timeout=30000)
                            mark('web_opened',url=urls[-1])
                            await page.screenshot(path=str(out/'web-opened.png'))
                        elif action=='web_input':
                            box=page.get_by_role('textbox',name='你的补充',exact=True)
                            await box.fill(cmd['text'])
                            await box.scroll_into_view_if_needed()
                            await asyncio.sleep(2)
                            mark('web_input',text=cmd['text'])
                            await page.get_by_role('button',name='提交补充',exact=True).click()
                        elif action=='web_scroll':
                            await page.mouse.wheel(0,cmd.get('pixels',500))
                        elif action=='web_history':
                            await page.get_by_text('完整讨论记录',exact=True).click()
                            mark('web_history')
                        elif action=='back':
                            await page.goto(terminal_url)
                            await page.wait_for_function('window.ready === true')
                            await page.evaluate('window.sendLine("")')
                            mark('returned_to_terminal')
                        elif action=='finish':
                            mark('recording_finished')
                            break
                    except Exception as exc:
                        mark('control_error',action=action,error=str(exc)[:500])
            finally:
                if process.poll() is None:
                    os.write(master,b'\x03')
                    await asyncio.sleep(1)
                if process.poll() is None:
                    os.killpg(process.pid,signal.SIGTERM)
                process.wait(timeout=10)
                loop.remove_reader(master)
                os.close(master)
                raw.close()
                http.shutdown()
                video=page.video
                await context.close()
                await video.save_as(str(out/'raw.webm'))
                await browser.close()
                print('Saved '+str(out/'raw.webm'),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--assets',required=True)
    parser.add_argument('--workspace',required=True)
    parser.add_argument('--output',required=True)
    parser.add_argument('--chromium',required=True)
    parser.add_argument('--db')
    parser.add_argument('--resume')
    parser.add_argument('--duration',type=int,default=600)
    asyncio.run(main(parser.parse_args()))
