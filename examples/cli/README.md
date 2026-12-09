# 本地文件与终端测试

2026-12-07，实际模型 `DeepSeek-V4-Flash-0731`。用户输入和文件内容为开发者构造，不是真实业务方案。

```bash
proposal-critic review --workspace examples/cli \
  --text '请读取 proposal.md，先说明文件中的唯一方案代号，再审查其中的设备预约设计。' \
  --json --db data/cli-smoke.db
```

用户输入只提供文件名，没有粘贴正文或代号。模型实际调用 `read_local_file`，读取 `proposal.md`，回复正确给出仅在文件中的 `Cedar-27`，并针对查询后插入的并发竞态展开审查。整个请求约 70 秒，期间显示读取文件、等待模型、接收回复和保存状态。

- `proposal.md`：被读取的输入文件。
- `response.json`：实际结构化回复。
- `session.json`：持久化结果，`local_files` 包含工具取得的文件正文。
- `TRANSCRIPT.md`：可阅读的问答记录。

本例证明本地读取与审查链路能够工作。回复中的数据库约束 SQL 是建议，未在 PostgreSQL 上执行，不能当作经过验证的迁移脚本。

另以确定性后端验证了真实终端中的欢迎卡片、命令输入、Tab 路径补全、Markdown 回复与退出。自动测试覆盖路径越界、符号链接、凭据文件、配置优先级、JSON 输出和 Web 恢复终端会话后继续保存；这部分是功能回归，不是模型质量评测。
