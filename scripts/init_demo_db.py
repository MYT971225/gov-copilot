"""初始化包含三年案件记录的 SQLite 演示数据库。"""

from datetime import date
from decimal import Decimal
from pathlib import Path
import sys

from sqlalchemy import MetaData, create_engine


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.schema_catalog import define_enforcement_cases_table  # noqa: E402


DEMO_DB_PATH = PROJECT_ROOT / "gov_copilot.db"
DISTRICTS = ("浦东新区", "徐汇区", "黄浦区", "静安区", "闵行区", "宝山区")
CASE_TYPES = ("市容环境", "违规经营", "垃圾分类", "户外广告", "施工管理")
STATUSES = ("已办结", "办理中", "已立案")
PENALTY_AMOUNTS = (
    Decimal("0.00"),
    Decimal("500.00"),
    Decimal("800.00"),
    Decimal("1200.00"),
    Decimal("1800.00"),
    Decimal("2500.00"),
    Decimal("3200.00"),
    Decimal("4500.00"),
    Decimal("6000.00"),
)
DISTRICT_BASE_CASES = {
    "浦东新区": 8,
    "闵行区": 7,
    "黄浦区": 5,
    "静安区": 5,
    "徐汇区": 4,
    "宝山区": 3,
}
DISTRICT_PENALTY_FACTORS = {
    "浦东新区": Decimal("1.05"),
    "闵行区": Decimal("1.20"),
    "黄浦区": Decimal("1.15"),
    "静安区": Decimal("1.00"),
    "徐汇区": Decimal("0.95"),
    "宝山区": Decimal("0.90"),
}
MONTH_ADJUSTMENTS = (-1, 0, 1, 2, 1, 0, -1, 0, 2, 1, 0, 1)
YEAR_ADJUSTMENTS = {2023: 0, 2024: 1, 2025: 2}


def build_demo_rows() -> list[dict[str, object]]:
    """生成具有区域差异、月度波动和金额相关性的确定性数据。"""
    rows: list[dict[str, object]] = []
    case_id = 1
    for year in (2023, 2024, 2025):
        for month in range(1, 13):
            for district_index, district in enumerate(DISTRICTS):
                local_adjustment = int(
                    (year + month + district_index * 2) % 5 == 0
                )
                case_count = max(
                    1,
                    DISTRICT_BASE_CASES[district]
                    + YEAR_ADJUSTMENTS[year]
                    + MONTH_ADJUSTMENTS[month - 1]
                    + local_adjustment,
                )
                for sequence in range(case_count):
                    day = 1 + ((month * 2 + district_index * 3 + sequence * 7) % 27)
                    base_penalty = PENALTY_AMOUNTS[
                        (year + month * 3 + district_index + sequence * 2)
                        % len(PENALTY_AMOUNTS)
                    ]
                    penalty_amount = (
                        base_penalty * DISTRICT_PENALTY_FACTORS[district]
                    ).quantize(Decimal("0.01"))
                    rows.append(
                        {
                            "id": case_id,
                            "case_date": date(year, month, day),
                            "district": district,
                            "case_type": CASE_TYPES[
                                (month + district_index + sequence) % len(CASE_TYPES)
                            ],
                            "status": STATUSES[
                                (year + month + district_index + sequence) % len(STATUSES)
                            ],
                            "penalty_amount": penalty_amount,
                        }
                    )
                    case_id += 1
    return rows


def initialize_demo_database(database_path: Path = DEMO_DB_PATH) -> int:
    """重建演示案件表、写入数据并返回插入行数。"""
    database_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    metadata = MetaData()
    cases = define_enforcement_cases_table(metadata)
    cases.drop(engine, checkfirst=True)
    metadata.create_all(engine)

    rows = build_demo_rows()
    with engine.begin() as connection:
        connection.execute(cases.insert(), rows)
    engine.dispose()
    return len(rows)


def main() -> None:
    """执行初始化并输出数据库位置和数据规模。"""
    row_count = initialize_demo_database()
    print(f"演示数据库已初始化：{DEMO_DB_PATH}")
    print(f"enforcement_cases 已写入 {row_count} 条演示数据。")


if __name__ == "__main__":
    main()
