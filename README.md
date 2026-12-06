# ProposalCritic

一个有状态的科研与工程方案审查 Agent。完整设计见 [IDEA.md](IDEA.md)。

## 研究探索与方案审查

现在支持一句话的研究方向。每轮由同一模型先规划流程和检索词，程序执行有界检索，再由模型结合结果讨论：

- `explore`：方向尚模糊，搜索相关论文，给出候选问题、最小实验与局限，再询问一个关键选择。
- `review`：已有任务、方法和评价设计，进入原有审查。流程根据用户实际补充切换，不按字数硬判断。

文献工具使用 OpenAlex（元数据与可用摘要），失败或无结果时回退 arXiv。无需额外检索密钥，但公开服务可能限流或不可用。单轮最多两个查询、每个来源返回最多四篇；会话内复用成功查询并去重。只发送短的公开主题关键词；程序拦截网址、邮箱、常见密钥样式和过长查询，这不是完整的敏感信息识别保证，未发表私有细节不应加入关键词。
引用 ID 和链接必须对应实际检索记录。文献标题/摘要可用于寻找线索，不能证明研究空白、论文全文结论或用户方法有效；检索失败会明确记录，不伪造来源。页面可查看检索记录，导出 JSON 包含来源和检索时间。

真实三轮回归：`python scripts/run_exploration.py`，输入与输出保存在 `examples/exploration/`。这是合成用户输入的实际 API 测试。

## 完整方案的真实 API 多轮示例

`examples/realistic/` 包含五份完整软件设计方案：设备预约、企业知识问答、报名收费、课程互评、故障告警。
每个目录的 `proposal.md` 为完整输入，`session.json` 保存实际模型返回及状态，`TRANSCRIPT.md` 展示全部对话，`FINAL_ANALYSIS.md` 为最终分析。
模拟用户根据 `author_facts.json` 中的事实卡逐轮回答当前问题。这是合成场景的真实 API 测试，不是真实用户研究，也不代表已经实施方案或完成其中的实验。

可直接读取本地 `config.json` 的 `api_key`、`api_url`、`model`；环境变量优先。配置文件已加入忽略列表，不应提交或分享。
本次经用户确认，将配置中的模型名修正为服务端可用的 `DeepSeek-V4-Flash-0731`；地址和密钥保持原值。

```bash
PROPOSAL_CRITIC_MODEL=DeepSeek-V4-Flash-0731 python scripts/run_realistic.py
PROPOSAL_CRITIC_MODEL=DeepSeek-V4-Flash-0731 streamlit run app.py
```

示例默认最多七轮（含首轮和最终分析），每轮保存检查点；再次运行会继续未完成记录并跳过已经完成的案例。需要全新评测时，请先将旧输出移至另一个目录保留。`--case 01_booking` 可运行单个案例。
页面支持查看全部对话、恢复 SQLite 中的会话、下载 JSON，以及随时结束并生成最终分析。应用默认最多十二轮，最后一轮必须生成总结，不会直接截断讨论。

## 安装与运行

```bash
python -m pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
```

已有 `config.json` 时可以跳过复制 `.env`。否则在 `.env` 设置 `OPENAI_API_KEY` 和 `PROPOSAL_CRITIC_MODEL`；使用兼容服务时再设置 `OPENAI_BASE_URL`。非空环境变量优先于配置文件。

页面固定使用真实模型，不再显示 sdk/demo 选择。开发者仍可通过脚本运行确定性流程测试：

```bash
python scripts/run_examples.py
```

演示后端只用于验证状态机、持久化和 UI，不代表大模型的实际审查质量。

## 命令行

交互式多轮审查（读取同一个 config.json）：

```bash
python -m proposal_critic.cli chat --file examples/realistic/01_booking/proposal.md
# 或粘贴多行方案，以单独一行 /send 提交
python -m proposal_critic.cli chat
# 恢复之前的会话
python -m proposal_critic.cli chat --resume 会话ID
```

每轮输入补充并回车；`/issues` 查看问题，`/summary` 生成最终分析，`/quit` 保存退出。`Ctrl+C` 可中断当前请求，之前完成的轮次保留。会话默认保存到 `data/proposal_critic.db`，与页面共用。

页面和 CLI 都显示实际执行状态、已用时间，并逐步展示回复。未完成的预览不提交到问题清单；只有完整输出校验成功后才保存。原始 JSON、内部分析字段不作为进度文字展示。
每轮现在包括流程规划和回复两次模型执行，必要时还会检索；总等待上限默认 300 秒，可通过 `PROPOSAL_CRITIC_TIMEOUT` 修改。检索词、运行状态和计时会持续显示。取消了 SDK 自动重试，避免故障时无提示地倍增等待。流式显示不会保证基础模型计算时间变短。

单轮命令保持可用；添加 `--json` 可输出完整结构化结果：

```bash
python -m proposal_critic.cli review --mode demo --text "你的方案"
python -m proposal_critic.cli review --mode sdk --file proposal.txt
```

## 测试

```bash
python -m unittest discover -s tests -v
python scripts/run_examples.py
```
