# ProposalCritic

一个可以读取本地方案、检索相关文献并与你多轮讨论的命令行 Agent。只有一句研究方向时先帮助形成草案，方案明确后再审查设计、证据和验证方法。输入 `/web` 可切换到网页继续同一会话。

技术栈：Python、OpenAI Agents SDK、Markdown Skills、SQLite、Rich / prompt-toolkit、Streamlit。不需要训练模型、向量数据库或额外的检索 API Key。工作方案见 [IDEA.md](IDEA.md)。

## 安装

需要 Python 3.11 或更新版本。获取包含此版本的仓库代码后，推荐通过 pipx 安装为独立命令：

```bash
git clone https://github.com/HaoLi555/proposalCritic-Agent.git
cd proposalCritic-Agent
pipx install .
proposal-critic
```

没有 pipx 时，也可在虚拟环境安装：

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
proposal-critic
```

Windows PowerShell 激活命令为 `.venv\Scripts\Activate.ps1`。开发时使用 `python -m pip install -e .`。当前以 Linux 为实际验证环境。

安装包包含完整提示词和 Web 入口。安装后可以进入自己的项目目录运行，不需要留在源码目录。此项目尚未发布到 PyPI，不要使用 `pip install proposal-critic` 下载同名未知包。

## 首次配置

首次启动且没有配置时，会出现引导；也可以随时运行：

```bash
proposal-critic config
```

- OpenAI：选择默认服务，只需输入 API Key，默认模型为 `gpt-5-mini`。
- OpenAI 兼容服务：输入 API Key、Base URL 和服务提供的模型名。服务需要支持工具调用和结构化输出；仅凭 Key 无法推断任意服务商的地址。

密钥隐藏输入，保存到 `~/.config/proposal-critic/config.json`（支持 `XDG_CONFIG_HOME`），POSIX 系统文件权限为 `0600`。配置优先级：非空环境变量 > 用户配置 > 源码目录已有 `config.json`。兼容既有 `api_key`、`api_url`、`model` 三个字段。

也可以设置 `OPENAI_API_KEY`、`OPENAI_BASE_URL`、`PROPOSAL_CRITIC_MODEL`。源码目录原有 `.env` 继续支持。项目工作目录里的任意 `config.json` 不会被自动当作 API 配置读取。

## 在终端使用

```bash
cd /path/to/your/project
proposal-critic
# 或指定允许读取的工作目录
proposal-critic --workspace /path/to/your/project
# 直接从文件或一句方向开始
proposal-critic --file docs/proposal.md
proposal-critic --text "想研究视觉变化下机械臂的安全泛化"
```

在对话框里可以输入：

```text
/read docs/proposal.md
请读取 docs/proposal.md，再结合 src/reservations.py 检查并发预约设计。
/web
```

第一行直接读取文件并提交讨论。第二行让模型按需调用本地文件工具，可先列出文件再阅读。相对路径以工作目录为准；带空格的路径直接跟在 `/read` 后即可。

界面提供欢迎卡片、Markdown 回复、代码高亮、运行状态与计时、流式预览、底部快捷键提示。Tab 补全命令和 `/read` 的路径，↑ 查本次运行的输入历史，Enter 发送。支持终端多行粘贴；也可使用 `/paste`，以单独一行 `/send` 提交。`--plain` 禁用装饰，管道环境自动使用纯文本。

| 命令 | 用途 |
| --- | --- |
| `/read 路径` | 读取本地文件并讨论 |
| `/files` | 列出支持读取的文件，最多 200 个 |
| `/web` | 在网页继续，终端按 Enter 返回并关闭本次网页服务 |
| `/issues` | 查看问题的优先级和状态 |
| `/summary` | 生成最终分析，保留未解决、待验证事项 |
| `/plan` | 整理当前已确认的设计，预览交接方案草稿 |
| `/save`、`/save PLAN-v2.md` | 阅读草稿后确认保存，只创建新 Markdown 文件 |
| `/continue` | 在阶段总结后继续修改，不丢失已有讨论 |
| `/sessions`、`/resume 完整ID` | 查看和恢复会话 |
| `/new` | 新建讨论 |
| `/retry` | 重试上次失败的输入 |
| `/help`、`/quit` | 帮助、退出 |

Ctrl+D 退出；输入时 Ctrl+C 清空输入，请求期间 Ctrl+C 中断并退出。只有已校验完成的轮次会保存。讨论结束后仍可查看记录，输入 `/new` 开始下一份方案。

本地文件目前支持 UTF-8 文本、Markdown、常见代码格式和带文字层的 PDF。普通文件不超过 200 KB，PDF 不超过 10 MB / 60 页，提取正文不超过 40000 字符；超限明确报错，不静默截断。模型工具累计文件上下文不超过 120000 字符。暂不支持 DOCX、扫描 PDF / OCR、图片或二进制格式。

读取工具只读，不执行命令；限制在选定工作目录内，包括解析符号链接后的真实路径。跳过隐藏目录、依赖目录和常见凭据配置文件。读取正文会发给配置的模型，并随会话保存在本机；文件名检查不是完整的敏感信息识别工具，请选择合适的工作目录。

交接方案由 `/plan` 整理，包含目标、已确认设计、实施任务、验收清单、伦理影响与未关闭问题。生成草稿不会自动写入工作目录；阅读后使用 `/save` 明确确认，默认保存为 `PLAN.md`。程序拒绝越界文件名、已有文件（包括符号链接）和过期草稿。继续补充后必须重新生成草稿；`/continue` 可重新打开已总结的讨论。网页提供相同的预览与确认保存流程。模型没有任意写文件或执行方案的工具，保存也不代表验收已通过。

## Web 与会话

在终端输入 `/web` 会在本机回环地址启动 Streamlit 并尝试打开浏览器，自动载入当前会话。网页期间终端等待；回到终端按 Enter 后关闭该服务，并重新加载网页保存的最新会话。也支持从空白终端在网页新建讨论后返回。不要同时在多个网页标签中编辑同一会话。

独立启动网页：

```bash
proposal-critic web
proposal-critic web --port 8502 --no-browser
```

Ctrl+C 停止独立 Web 服务。网页支持本地文件路径、连续讨论、问题清单、文献来源、历史恢复和 JSON 导出。旧命令 `streamlit run app.py` 仍可从源码目录运行。

SSH 服务器不能直接打开你电脑上的浏览器。可固定端口启动并转发，例如：

```bash
# 服务器上
proposal-critic --port 8502 --no-browser
# 然后在 Agent 中输入 /web
# 自己电脑另开终端
ssh -L 8502:127.0.0.1:8502 user@server
```

再在自己电脑打开 `http://127.0.0.1:8502`。Web 默认只监听回环地址。

会话默认保存在 `~/.local/share/proposal-critic/<工作目录标识>/sessions.db`，支持 `XDG_DATA_HOME`。不同工作目录分别保存；同一目录的终端与网页共享数据库。源码目录已有的 `data/proposal_critic.db` 会继续使用。可用 `--db` 或 `PROPOSAL_CRITIC_DB` 覆盖路径。

## Agent Flow

```text
用户输入 / 本地文件
  → 同一模型规划流程，必要时调用本地读取工具
  → explore：公开文献检索 → 候选问题、最小实验、局限 → 用户选择
    review：审查具体目标、设计、假设和验证方法 → 一个主要追问
  → 校验引用和问题状态 → 保存 SQLite → 下一轮或最终分析
```

规划与回复使用同一模型，按用户确认的内容切换流程，不按字数判断。单轮可以多次调用文件工具。正常轮次含流程规划和回复两次模型执行；工具调用可能增加模型执行次数。默认整轮上限 300 秒，可用 `PROPOSAL_CRITIC_TIMEOUT` 修改。真实执行状态、查询关键词和计时持续显示；流式界面不保证模型计算更快。

文献来自 OpenAlex，失败或无结果时回退 arXiv；每轮最多两个查询、每个来源最多四篇，会话内缓存并去重。当前读取的是元数据与可用摘要，不是全文。引用 ID 和链接必须来自实际检索记录，但这不能证明研究空白、语义归因或用户方法有效。

实际使用的提示词在 `proposal_critic/prompts/`，随安装包分发。`skills/proposal-review/` 保留可发现入口，指向同一份规范。

## 脚本、示例与验证

```bash
proposal-critic review --file docs/proposal.md --json
python -m proposal_critic --help
python -m unittest discover -s tests -v
python -m build --wheel
```

单轮 `review --json` 的标准输出为结构化结果，进度在标准错误流；原来的 `python -m proposal_critic.cli ...` 仍可用。

- [CLI 本地文件实例](examples/cli/README.md)：真实模型调用读取工具，并核对仅存在于文件中的标记。
- [研究探索实例](examples/exploration/README.md)：一句方向 → 文献讨论 → 明确方案审查。
- [五份完整软件方案](examples/realistic/REPORT.md)：完整输入、多轮讨论、最终分析与质性复核。

上述用户输入为合成场景，模型回复实际调用 API，不是真实用户研究或方案实验已经通过。`DemoBackend` 仅在开发测试中使用，不出现在正常用户的运行模式选择中。历史短规则演示仍保留在 `examples/`。
