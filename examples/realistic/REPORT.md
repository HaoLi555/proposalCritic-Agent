# 完整方案多轮 API 运行记录

模型输出来自实际 API。用户为基于预先编写事实卡的模拟用户，不是真实使用证据。以下仅统计交互结构；不把问题数量或结束状态当作客观性评分。

| 案例 | Agent 轮数 | 独立讨论的问题数 | 问题总数 | 最终分析 | 状态分布 |
| --- | ---: | ---: | ---: | --- | --- |
| [01_booking](01_booking/TRANSCRIPT.md) | 7 | 6 | 7 | [已生成](01_booking/FINAL_ANALYSIS.md) | {'待验证': 4, '已解决': 1, '待澄清': 2} |
| [02_knowledge](02_knowledge/TRANSCRIPT.md) | 6 | 5 | 7 | [已生成](02_knowledge/FINAL_ANALYSIS.md) | {'待验证': 4, '暂缓': 1, '待澄清': 1, '已解决': 1} |
| [03_orders](03_orders/TRANSCRIPT.md) | 6 | 5 | 8 | [已生成](03_orders/FINAL_ANALYSIS.md) | {'已解决': 5, '待验证': 1, '待澄清': 2} |
| [04_peerreview](04_peerreview/TRANSCRIPT.md) | 6 | 5 | 9 | [已生成](04_peerreview/FINAL_ANALYSIS.md) | {'已解决': 4, '待验证': 1, '待澄清': 4} |
| [05_incident](05_incident/TRANSCRIPT.md) | 6 | 5 | 7 | [已生成](05_incident/FINAL_ANALYSIS.md) | {'已解决': 4, '待澄清': 3} |

每个案例保留完整输入、逐轮回答、问题状态变化和原始结构化 JSON。人工质性评价见 EVALUATION.md。