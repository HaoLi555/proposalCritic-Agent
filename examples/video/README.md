# ProposalCritic 实录演示

录制日期：2026-12-09。成片为约 2 分 30 秒的无声中文字幕 MP4，1440 × 1080，H.264，约 5.8 MB。

## 成片与记录

- [剪辑版 MP4](ProposalCritic-demo.mp4)
- [三轮完整文字对话](take-04/TRANSCRIPT.md)
- [最终会话 JSON](take-04/session.json)
- [第一段原始录屏](take-03/raw.webm)、[恢复会话后的补录](take-04/raw.webm)
- [剪辑区间与倍速](edit-plan.json)、[成片时间轴](timeline.json)
- [被读取的本地方案](workspace/proposal.md)

视频及原始录屏保存在本机，已加入 Git 忽略规则，未发布到远程。上述媒体链接在保留本地录制产物时有效。

## 实际完成的流程

1. 启动真实 `proposal-critic`，读取工作目录中的 `proposal.md`。
2. 第一轮：Agent 发现预约创建的“先检查、再写入”并发竞态，提出机制选择。
3. 第二轮：用户确认 PostgreSQL 排他约束，同时明确测试未执行；Agent 保持“待验证”，继续讨论维护与预约的跨表冲突。
4. 输入 `/web`，在服务器的无头 Chromium 中实际打开 Streamlit，恢复同一会话和问题清单。
5. 第三轮：从网页提交统一占用表、管理员确认和事务 outbox 的设计；Agent 继续追问确认列表过期带来的并发问题。
6. 返回终端，重新载入网页保存的会话，`/issues` 显示更新后的问题状态，然后退出。

会话 ID：`a9048fef02e241f4a3f1142ee1a30bd5`，最终保存三轮，仍可继续讨论。

用户输入是为演示构造的方案和回答；回复实际调用配置中的 `DeepSeek-V4-Flash-0731`，未用 DemoBackend，也未重写模型回复。录制期间没有执行方案里的数据库迁移或验收测试。

## 录制与剪辑说明

终端画面是 xterm.js 连接真实 PTY，装饰边框不属于产品本身；PTY 内运行的是已安装的命令行程序。网页画面是 Playwright 打开的真实 Streamlit 页面。服务器不需要物理显示器或桌面，现有无头 Chromium 足以打开网页并录像，本次没有使用 Xvfb。

第一段录制进程在网页第三轮尚未保存时退出，前两轮和网页画面已保留；随后从同一个 SQLite 会话恢复并补录第三轮。成片明确标注了补录切换，没有将它包装成一次不中断的运行。

真实轮次用时约为 110 秒、100 秒、146 秒。剪掉操作间的空白停留，对等待片段使用 18 / 16 / 24 倍速，部分流式输出使用 2 倍速；字幕逐段标明倍速。没有配音或背景音乐。所有剪辑区间保存在 `edit-plan.json`，原始记录可供核对。

## 重剪和重新录制

重剪现有素材（需要 FFmpeg 与 Noto CJK 字体）：

```bash
python scripts/edit_demo.py examples/video/edit-plan.json
```

重新录制需要额外的录制环境，不影响 Agent 的产品依赖：

```bash
python -m venv --system-site-packages /tmp/proposal-video-tools
/tmp/proposal-video-tools/bin/pip install -r scripts/recording-requirements.txt
/tmp/proposal-video-tools/bin/playwright install chromium ffmpeg
```

将 `@xterm/xterm@5.5.0` 的 `lib/xterm.js` 和 `css/xterm.css` 放在一个临时素材目录，再运行 `scripts/record_demo.py`，指定 `--assets`、`--workspace`、新的 `--output` 目录和 `--chromium` 可执行文件路径。脚本启动本机终端页面并录像，`control.json` 给出控制地址；可在浏览器直接操作终端，也可向该地址 POST JSON：

```json
{"action":"input","text":"/read proposal.md","stage":"读取本地方案"}
```

后续支持 `input`、`web`（先在终端执行 `/web`）、`web_input`、`screenshot`、`back`、`finish`。恢复录制可指定 `--db` 和 `--resume`；录制默认最多 600 秒，到时自动结束并保存视频。应主动发送 `finish`，让录制器正常关闭视频文件。

## 在自己的浏览器访问服务器

服务器可以启动网页，但本机浏览器不会直接访问到服务器的 `127.0.0.1`。例如：

```bash
# 服务器
proposal-critic web --port 8502 --no-browser
# 自己电脑，另一个终端
ssh -L 8502:127.0.0.1:8502 用户名@服务器地址
```

再打开 `http://127.0.0.1:8502`。本次录制的专用网页服务已随演示退出停止。
