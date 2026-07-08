# Prompts

> 本文件约定提示词目录的职责和后续组织方式。

这里存放版本化的提示词模板，当前包括：

- `sql_prompt.md`：根据数据字典和用户问题生成只读 SQL。
- `insight_prompt.md`：仅依据真实查询结果生成简短中文总结。
- `report_prompt.md`：根据固定年度查询结果生成结构化 Markdown 报告。
- `warning_prompt.md`：仅润色规则已经确认的预警说明和建议。

后续可继续增加：

- `intent_prompt.md`：复杂问题的意图和查询类型识别。
- `analysis_prompt.md`：根据真实查询结果生成事实型总结。

模板中不得写入 API Key、数据库密码或真实敏感数据。
