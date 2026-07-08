"""集中维护 NL2SQL 使用的演示数据表结构和业务字段说明。"""

from dataclasses import dataclass

from sqlalchemy import BigInteger, Column, Date, MetaData, Numeric, String, Table


ENFORCEMENT_CASE_TABLE = "enforcement_cases"


@dataclass(frozen=True)
class SchemaContext:
    """描述提供给模型的受控数据库上下文。"""

    table_schema: str
    field_descriptions: str


def define_enforcement_cases_table(metadata: MetaData) -> Table:
    """在指定 MetaData 中定义与 NL2SQL 数据字典一致的案件表。"""
    return Table(
        ENFORCEMENT_CASE_TABLE,
        metadata,
        Column("id", BigInteger, primary_key=True),
        Column("case_date", Date, nullable=False),
        Column("district", String(100), nullable=False),
        Column("case_type", String(100), nullable=False),
        Column("status", String(50), nullable=False),
        Column("penalty_amount", Numeric(12, 2), nullable=False),
    )


ENFORCEMENT_CASE_SCHEMA = SchemaContext(
    table_schema="""CREATE TABLE enforcement_cases (
    id BIGINT PRIMARY KEY,
    case_date DATE NOT NULL,
    district VARCHAR(100) NOT NULL,
    case_type VARCHAR(100) NOT NULL,
    status VARCHAR(50) NOT NULL,
    penalty_amount DECIMAL(12, 2) NOT NULL
);""",
    field_descriptions="""- `id`：案件唯一编号，仅用于去重或明细定位。
- `case_date`：案件办理日期，用于年度、月度和趋势统计。
- `district`：案件所属行政区域，用于区域筛选和排行。
- `case_type`：案件类型。
- `status`：案件办理状态，例如“已办结”“办理中”。
- `penalty_amount`：处罚金额，单位为人民币元；无处罚时为 0。""",
)
