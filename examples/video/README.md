# ProposalCritic 实录演示

素材录制于 2026-12-09，最终剪辑更新于 2026-12-10。最新成片为 3 分 10 秒的无声中文字幕 MP4，1440 × 1080，H.264，约 5.8 MB。使用当前九页 HTML，包含项目介绍、原始方案、终端与网页多轮讨论、确认保存 PLAN.md 和发布总结。

九页版已补充项目价值与项目亮点的讲解字幕，原示例交互片段完整复用；开头保留指定欢迎词，所有 HTML 页面均有字幕。

## 成片与记录

- [最新九页版视频 MP4](ProposalCritic-nine-pages.mp4)、[字幕 SRT](ProposalCritic-nine-pages.srt)
- [此前七页版视频](ProposalCritic-final.mp4)、[七页版字幕](ProposalCritic-final.srt)
- [上一版发布视频](ProposalCritic-release.mp4) 保留供比对。
- [HTML 介绍入口](presentation/01-intro.html)、[课程要求对应说明](presentation/README.md)
- [五轮完整文字对话](take-06/TRANSCRIPT.md)、[最终会话 JSON](take-06/session.json)
- [原始本地方案](workspace/proposal.md)、[确认保存的交接方案](workspace/PLAN.md)
- [九页版剪辑配置](nine-page-plan.json)、[成片时间轴](nine-page-timeline.json)
- 原始录屏：[第一、二轮](take-03/raw.webm)、[第三轮网页讨论](take-04/raw.webm)、[第四轮](take-05/raw.webm)、[第五轮与保存](take-06/raw.webm)
- [旧版演示 MP4](ProposalCritic-demo.mp4) 保留供比对。

视频及原始录屏保存在本机，已加入 Git 忽略规则，未发布到远程。上述媒体链接在保留本地录制产物时有效。

## 实际完成的流程

1. 启动真实 `proposal-critic`，读取工作目录中的 `proposal.md`。
2. 第一轮：Agent 发现预约创建的“先检查、再写入”并发竞态，提出机制选择。
3. 第二轮：用户确认 PostgreSQL 排他约束，同时明确测试未执行；Agent 保持“待验证”，继续讨论维护与预约的跨表冲突。
4. 输入 `/web`，在服务器的无头 Chromium 中实际打开 Streamlit，恢复同一会话和问题清单。
5. 第三轮：从网页提交统一占用表、管理员确认和事务 outbox 的设计；Agent 继续追问确认列表过期带来的并发问题。
6. 返回终端，重新载入网页保存的会话，`/issues` 显示更新后的问题状态。
7. 继续两轮讨论，确认所有相关写入口的加锁规则、冲突处理与权限；验收测试仍标记待验证。
8. `/plan` 生成交接草稿，用户通过 `/save` 确认后写入工作目录中的 `PLAN.md`。可通过 `/continue` 重新打开已结束的讨论。
9. 结尾展示实际落盘的设计、实施任务、验收清单及未关闭问题。

会话 ID：`a9048fef02e241f4a3f1142ee1a30bd5`，最终保存五轮，以及对应的交接草稿。

用户输入是为演示构造的方案和回答；回复实际调用配置中的 `DeepSeek-V4-Flash-0731`，未用 DemoBackend，也未重写模型回复。录制期间没有执行方案里的数据库迁移或验收测试。

## 录制与剪辑说明

终端画面是 xterm.js 连接真实 PTY，装饰边框不属于产品本身；PTY 内运行的是已安装的命令行程序。网页画面是 Playwright 打开的真实 Streamlit 页面。服务器不需要物理显示器或桌面，现有无头 Chromium 足以打开网页并录像，本次没有使用 Xvfb。

录屏素材跨多次录制拼接：第一段录制中断后恢复了同一会话，随后补充第四、五轮及保存流程。发布版按任务顺序剪辑，不显示“补录说明”等制作过程字幕，也不显示终端上方的旧副标题和“真实终端”标签，保留 DeepSeek API 说明。原始录屏与时间轴可供核对。

九页版先展示六页项目介绍，再展示原始方案和交互，最后展示保存结果与项目总结。每页均有独立讲解字幕；开头使用用户指定的欢迎词。HTML 截图采用统一的 1440 × 1000 画布，视频底部增加 80 像素字幕区。截图时仅隐藏伦理设计页与原始方案页原有底部字幕，避免与视频讲解字幕重复，HTML 文件本身不变。示例部分直接复制上一版的 16 个剪辑片段（共 108.52 秒），未重新编码或修改其中的交互。模型等待和重复停留已裁剪，一处流式输出为 3 倍速并标注；完整回复仍保存在文字记录中。页面删除了装饰口号，所有 HTML 中的间隔点已替换为空格。

## 重剪和重新录制

重剪现有素材（需要 FFmpeg 与 Noto CJK 字体）：

```bash
python scripts/build_presentation.py
# nine-page-plan.json 使用 nine-page-slides/ 下的定稿截图
# 以及 release-clips/ 下保留的原示例片段
python scripts/edit_demo.py examples/video/nine-page-plan.json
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
