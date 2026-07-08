# GovCopilot 架构设计

> 本文件描述系统模块边界、依赖方向与渐进式演进方案。

## 分层建议

```text
Streamlit 页面层
    ↓
问数编排层（意图、SQL、查询、分析）
    ↓
领域服务层（校验、图表推荐、结果格式化）
    ↓
基础设施层（LLM、SQLAlchemy、配置、日志）
```

## 当前实现

- `streamlit_app.py`：Streamlit 页面入口。
- `app/ui/dashboard.py`：展示数据库概览指标、数据口径说明并组装各页面模块。
- `app/ui/nl2sql_panel.py`：调用真实 NL2SQL 并展示总结、图表、表格与查询过程。
- `app/ui/report_panel.py`：选择年份并展示年度报告、指标卡和报告图表。
- `app/ui/warning_panel.py`：选择年份并展示结构化智能预警卡片。
- `app/core/config.py`：集中读取 `.env` 配置。
- `app/core/data_scope.py`：集中维护年度、月份边界和页面口径描述。
- `app/core/dashboard_metrics.py`：从演示数据库生成首页真实统计指标。
- `app/core/database.py`：创建 SQLAlchemy 引擎，提供连接测试和安全只读查询服务。
- `app/core/llm_client.py`：封装 DeepSeek 的 OpenAI 兼容调用、错误处理和连通测试。
- `app/core/insight_generator.py`：基于查询结果生成 LLM 总结或规则兜底总结。
- `app/core/chart_generator.py`：根据查询类型选择指标卡、柱状图或折线图。
- `app/core/report_generator.py`：执行固定安全 SQL，生成规则报告或 LLM 润色报告。
- `app/core/warning_generator.py`：执行固定安全 SQL，并按明确阈值生成规则预警。
- `app/core/schema_catalog.py`：维护提供给 NL2SQL 的受控表结构和字段口径。
- `app/core/sql_validator.py`：作为所有外部 SQL 执行前的统一安全校验入口。
- `app/services/nl2sql.py`：编排问题范围识别、Prompt、SQL 校验和数据库执行。
- `app/prompts/sql_prompt.md`：受控的 NL2SQL Prompt 模板。
- `app/prompts/report_prompt.md`：约束年度报告结构和事实边界。
- `app/prompts/warning_prompt.md`：限制模型只能润色已由规则确认的预警文本。
- `scripts/init_demo_db.py`：初始化本地 SQLite 演示案件数据。

## 设计原则

- 页面不直接拼接或执行 SQL。
- LLM 调用、SQL 校验、数据库执行相互隔离。
- 数据库账号采用最小权限，生产环境使用只读账号。
- 每一步保留结构化输入输出，便于审计与评测。
- SQLite 与 MySQL 的差异收敛在数据访问层。
- 首页、智能查询、年度报告和智能预警统一使用 `enforcement_cases` 及共享日期边界。
