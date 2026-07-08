"""从演示数据库生成首页治理数据概览指标。"""

from dataclasses import dataclass
from functools import lru_cache

import pandas as pd
from sqlalchemy.exc import SQLAlchemyError

from app.core.data_scope import month_bounds, previous_month, year_bounds
from app.core.database import DatabaseService, get_database_service
from app.core.schema_catalog import ENFORCEMENT_CASE_TABLE


@dataclass(frozen=True)
class DashboardMetrics:
    """保存首页四张指标卡的真实统计值和口径。"""

    scope_year: int
    total_cases: int
    total_penalty: float
    year_on_year: float | None
    month_on_month: float | None
    latest_month: str
    previous_month: str


@dataclass(frozen=True)
class DashboardMetricsResult:
    """表示首页指标查询状态。"""

    success: bool
    metrics: DashboardMetrics | None = None
    error_message: str | None = None


def build_latest_date_query() -> str:
    """构建用于确定最新演示年份的安全查询。"""
    return f"""SELECT MAX(case_date) AS latest_case_date
FROM {ENFORCEMENT_CASE_TABLE}
LIMIT 1;"""


def build_dashboard_metrics_query(latest_date: pd.Timestamp) -> str:
    """按最新数据年份构建首页四项指标的固定查询。"""
    year = int(latest_date.year)
    year_start, year_end = year_bounds(year)
    previous_year_start, _ = year_bounds(year - 1)
    latest_month_start, latest_month_end = month_bounds(year, int(latest_date.month))
    previous_year, previous_month_number = previous_month(year, int(latest_date.month))
    previous_month_start, previous_month_end = month_bounds(
        previous_year,
        previous_month_number,
    )
    return f"""SELECT
    COALESCE(SUM(CASE WHEN case_date >= '{year_start}' AND case_date < '{year_end}' THEN 1 ELSE 0 END), 0) AS total_cases,
    COALESCE(SUM(CASE WHEN case_date >= '{year_start}' AND case_date < '{year_end}' THEN penalty_amount ELSE 0 END), 0) AS total_penalty,
    COALESCE(SUM(CASE WHEN case_date >= '{previous_year_start}' AND case_date < '{year_start}' THEN 1 ELSE 0 END), 0) AS previous_year_cases,
    COALESCE(SUM(CASE WHEN case_date >= '{latest_month_start}' AND case_date < '{latest_month_end}' THEN 1 ELSE 0 END), 0) AS latest_month_cases,
    COALESCE(SUM(CASE WHEN case_date >= '{previous_month_start}' AND case_date < '{previous_month_end}' THEN 1 ELSE 0 END), 0) AS previous_month_cases
FROM {ENFORCEMENT_CASE_TABLE}
WHERE case_date >= '{previous_year_start}' AND case_date < '{year_end}'
LIMIT 1;"""


def _change_ratio(current: float, previous: float) -> float | None:
    """计算变化率，基期为零时返回None。"""
    return None if previous == 0 else current / previous - 1


class DashboardMetricsService:
    """通过统一数据库服务查询首页真实指标。"""

    def __init__(self, database_service: DatabaseService) -> None:
        self.database_service = database_service

    def load(self) -> DashboardMetricsResult:
        """查询最新日期及其年度、同比和环比指标。"""
        latest_result = self.database_service.execute_select(build_latest_date_query())
        if not latest_result.success or latest_result.data is None:
            return DashboardMetricsResult(
                False,
                error_message=f"首页指标查询失败：{latest_result.message}",
            )
        if latest_result.data.empty or pd.isna(
            latest_result.data.iloc[0].get("latest_case_date")
        ):
            return DashboardMetricsResult(
                False,
                error_message="演示数据库中暂无可用于首页统计的数据。",
            )

        latest_date = pd.to_datetime(latest_result.data.iloc[0]["latest_case_date"])
        metrics_result = self.database_service.execute_select(
            build_dashboard_metrics_query(latest_date)
        )
        if not metrics_result.success or metrics_result.data is None:
            return DashboardMetricsResult(
                False,
                error_message=f"首页指标查询失败：{metrics_result.message}",
            )
        if metrics_result.data.empty:
            return DashboardMetricsResult(False, error_message="首页指标查询结果为空。")

        row = metrics_result.data.iloc[0]
        year = int(latest_date.year)
        previous_year, previous_month_number = previous_month(
            year,
            int(latest_date.month),
        )
        metrics = DashboardMetrics(
            scope_year=year,
            total_cases=int(row["total_cases"]),
            total_penalty=float(row["total_penalty"]),
            year_on_year=_change_ratio(
                float(row["total_cases"]),
                float(row["previous_year_cases"]),
            ),
            month_on_month=_change_ratio(
                float(row["latest_month_cases"]),
                float(row["previous_month_cases"]),
            ),
            latest_month=f"{year}-{int(latest_date.month):02d}",
            previous_month=f"{previous_year}-{previous_month_number:02d}",
        )
        return DashboardMetricsResult(True, metrics=metrics)


@lru_cache(maxsize=1)
def get_dashboard_metrics_service() -> DashboardMetricsService:
    """使用项目数据库配置创建首页指标服务。"""
    return DashboardMetricsService(get_database_service())


def get_dashboard_metrics() -> DashboardMetricsResult:
    """安全加载首页指标并返回友好错误。"""
    try:
        return get_dashboard_metrics_service().load()
    except (RuntimeError, ValueError, SQLAlchemyError):
        return DashboardMetricsResult(
            False,
            error_message="首页指标服务初始化失败，请检查数据库配置。",
        )
