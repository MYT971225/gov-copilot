# GovCopilot 政务数据智能助手

> 基于大语言模型的政务数据智能分析平台，让不懂 SQL 的业务人员也能通过自然语言完成数据查询、图表分析、报告生成和异常预警。

## 项目背景

传统政务数据查询通常需要经过以下流程：

```text
业务人员提出问题 → 数据人员编写 SQL → 整理 Excel → 反馈查询结果
```

这类流程依赖数据人员响应，业务问题与数据结果之间存在沟通和交付成本。GovCopilot 尝试将 LLM、NL2SQL、数据库查询、可视化和结果分析组织成一条可演示的数据分析工作流，帮助业务人员使用自然语言完成常见案件数据查询。

本项目是个人 AI 应用作品集，不代表真实政务生产系统，也不宣称已经在政府单位落地。

## 核心功能

- 自然语言查询：使用中文描述年份、区域、指标和分析需求。
- NL2SQL：将受支持的问题转换为只读 SQL。
- SQL 安全校验：执行前检查只读限制、危险关键字、单语句、表白名单和行数上限。
- 查询结果表格：使用 pandas 和 Streamlit 展示结构化结果。
- 自动图表生成：区域排行使用柱状图，月度趋势使用折线图。
- AI 分析总结：基于实际查询结果生成事实型总结，模型不可用时使用规则兜底。
- 年度分析报告：汇总年度案件数、处罚金额、区域排名和月度趋势。
- 智能预警中心：按固定阈值识别区域和月度指标中的明显偏离。
- 数据口径说明：首页、智能查询、报告和预警统一使用同一演示数据表。

## 系统架构

```mermaid
flowchart TD
    U["用户问题"] --> UI["Streamlit 前端"]
    UI --> N["NL2SQL Service"]
    N --> L["LLMClient"]
    L --> N
    N --> V["SQLValidator"]
    V --> D["DatabaseService"]
    D --> DB[("SQLite / MySQL")]

    D --> C["ChartGenerator"]
    D --> I["InsightGenerator"]
    C --> UI
    I --> UI

    UI --> R["ReportGenerator"]
    R --> V
    R --> UI

    UI --> W["WarningGenerator"]
    W --> V
    W --> UI

    UI --> M["DashboardMetrics"]
    M --> V
```

页面层负责输入和展示，业务模块负责流程编排。所有查询 SQL 都必须通过 `SQLValidator`，再由 `DatabaseService` 执行。年度报告和智能预警使用固定 SQL 与明确规则，不允许 LLM 决定是否产生预警。

## AI 工作流

```mermaid
flowchart LR
    A["用户自然语言问题"] --> B["意图识别"]
    B --> C["Prompt 生成"]
    C --> D["LLM 生成 SQL"]
    D --> E["SQL 安全校验"]
    E --> F["查询数据库"]
    F --> G["图表生成"]
    G --> H["AI 总结"]
    H --> I["返回用户"]
```

针对高频演示问题，系统内置了稳定的意图识别与 SQL 模板策略，用于保证核心场景的可复现性；其他受支持问题仍通过 Prompt 和 LLM 生成候选 SQL。无论哪种路径，生成结果都必须经过 `SQLValidator` 校验后才能执行。

## 技术栈

- Python
- Streamlit
- SQLAlchemy
- SQLite / MySQL
- DeepSeek / OpenAI-compatible API
- pandas
- Plotly
- pytest

## 项目截图

### 首页与治理数据概览

![首页 Hero 与治理数据概览](screenshots/01_overview.png)

### NL2SQL 智能查询结果

![智能数据分析与 NL2SQL 查询结果](screenshots/02_nl2sql.png)

### AI 年度分析报告

![AI 年度分析报告](screenshots/03_report.png)

### 智能预警中心

![智能预警中心](screenshots/04_warning.png)

### 数据口径说明

![数据口径说明](screenshots/05_scope.png)

## 快速开始

### 1. 创建虚拟环境

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

macOS 或 Linux 使用：

```bash
python -m venv .venv
source .venv/bin/activate
```

### 2. 安装依赖

```powershell
python -m pip install -r requirements.txt
```

### 3. 创建本地配置

PowerShell：

```powershell
Copy-Item .env.example .env
```

macOS 或 Linux：

```bash
cp .env.example .env
```

默认配置使用 SQLite。需要调用 DeepSeek 时，请只在本地 `.env` 中填写 `LLM_API_KEY`，不要将真实密钥提交到版本库。

### 4. 初始化 demo 数据库

```powershell
python scripts/init_demo_db.py
```

该命令会在项目根目录生成 `gov_copilot.db`，并写入 2023—2025 年的确定性演示案件数据。

### 5. 启动 Streamlit

```powershell
python -m streamlit run streamlit_app.py
```

浏览器访问 `http://localhost:8501`。

## 示例问题

- `2025年全年案件数量是多少？`
- `2025年处罚金额总额是多少？`
- `2025年哪个区案件数量最多？`
- `2025年哪个区处罚金额最高？`
- `2025年案件数量月度趋势怎么样？`

## 测试

```powershell
python -m pytest -q
```

测试覆盖 SQL 安全校验、NL2SQL 编排、数据库访问、图表与总结生成、年度报告、智能预警以及跨模块数据一致性。

## 项目亮点

- 不是通用聊天机器人，而是面向业务数据分析流程的 AI Copilot。
- LLM 生成的 SQL 被视为不可信输入，必须经过 `SQLValidator` 才能执行。
- 首页、NL2SQL、年度报告和智能预警基于同一套 demo 数据库，保证统计口径一致。
- 页面提供数据口径与查询范围说明，便于用户理解数字来源和时间边界。
- 报告内容和预警依据只引用查询结果，不编造政策、现实原因或外部背景。
- 项目场景来源于政务数字化项目中的真实数据分析需求，重点模拟业务人员提出问题、系统自动查询数据并生成分析结果的工作流。
- 项目结构可映射到政务、城市治理和执法案件等数据分析场景。

## 当前限制

- 当前使用 SQLite demo 数据库，不包含真实政务案件数据。
- 当前仅支持案件数量、处罚金额、区域排行和趋势分析等有限问题类型。
- NL2SQL 仍依赖 Prompt、意图规则和 SQL 安全约束，不能保证任意复杂问题均可正确查询。
- 暂未实现多轮对话。
- 暂未实现真实定时预警、消息推送和预警闭环。
- 暂未接入真实政务生产系统，也未完成生产环境安全与性能验证。

## Roadmap

- [x] v0.1：NL2SQL 查询
- [x] v0.2：AI 总结与图表
- [x] v0.3：年度报告
- [x] v0.4：智能预警
- [x] v0.5：数据口径统一
- [ ] v1.0：项目文档、演示视频、部署说明

## 求职说明

本项目是个人 AI 应用作品集项目，重点展示从真实业务场景出发，设计并实现 LLM + 数据分析工作流的能力，包括需求拆解、Prompt 管理、SQL 安全、数据库查询、可视化、结果总结、规则分析和工程化测试。
