"""验证 SQLite 演示数据库的表结构、数据量和业务覆盖范围。"""

from sqlalchemy import create_engine, inspect

from scripts.init_demo_db import DISTRICTS, initialize_demo_database


def test_initialize_demo_database_creates_expected_data(tmp_path) -> None:
    """初始化脚本应生成三年、十二个月和六个区域的演示案件。"""
    database_path = tmp_path / "demo.db"

    inserted_rows = initialize_demo_database(database_path)

    assert inserted_rows >= 100
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    columns = {
        column["name"] for column in inspect(engine).get_columns("enforcement_cases")
    }
    assert columns == {
        "id",
        "case_date",
        "district",
        "case_type",
        "status",
        "penalty_amount",
    }

    with engine.connect() as connection:
        years = {
            row[0]
            for row in connection.exec_driver_sql(
                "SELECT DISTINCT substr(case_date, 1, 4) FROM enforcement_cases"
            )
        }
        months = {
            row[0]
            for row in connection.exec_driver_sql(
                "SELECT DISTINCT substr(case_date, 6, 2) FROM enforcement_cases"
            )
        }
        districts = {
            row[0]
            for row in connection.exec_driver_sql(
                "SELECT DISTINCT district FROM enforcement_cases"
            )
        }
        total_penalty = connection.exec_driver_sql(
            "SELECT SUM(penalty_amount) FROM enforcement_cases"
        ).scalar_one()
        district_stats = connection.exec_driver_sql(
            """SELECT district, COUNT(*) AS case_count,
                      SUM(penalty_amount) AS total_penalty
               FROM enforcement_cases
               WHERE substr(case_date, 1, 4) = '2025'
               GROUP BY district"""
        ).all()
        monthly_counts = connection.exec_driver_sql(
            """SELECT substr(case_date, 6, 2) AS month, COUNT(*)
               FROM enforcement_cases
               WHERE substr(case_date, 1, 4) = '2025'
               GROUP BY month"""
        ).all()

    engine.dispose()
    assert years == {"2023", "2024", "2025"}
    assert len(months) == 12
    assert districts == set(DISTRICTS)
    assert total_penalty > 0

    counts = {row[0]: row[1] for row in district_stats}
    penalties = {row[0]: float(row[2]) for row in district_stats}
    assert counts["浦东新区"] > counts["闵行区"]
    assert counts["闵行区"] > counts["黄浦区"]
    assert counts["静安区"] > counts["徐汇区"] > counts["宝山区"]
    assert len(set(counts.values())) >= 5
    assert len({row[1] for row in monthly_counts}) >= 4

    top_case_regions = set(sorted(counts, key=counts.get, reverse=True)[:3])
    top_penalty_regions = set(
        sorted(penalties, key=penalties.get, reverse=True)[:3]
    )
    assert len(top_case_regions & top_penalty_regions) >= 2
    assert len(
        {round(penalties[name] / counts[name], 2) for name in counts}
    ) > 1
