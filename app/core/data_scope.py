"""集中维护统计模块共用的年度边界和数据库月份表达式。"""

from datetime import date
import re


def year_bounds(year: int) -> tuple[str, str]:
    """返回左闭右开的年度日期边界。"""
    if year < 1900 or year > 2100:
        raise ValueError("年份超出允许范围。")
    return f"{year}-01-01", f"{year + 1}-01-01"


def month_sql_expression(dialect_name: str, column: str = "case_date") -> str:
    """返回SQLite或MySQL兼容的年月分组表达式。"""
    if dialect_name == "mysql":
        return f"DATE_FORMAT({column}, '%Y-%m')"
    return f"strftime('%Y-%m', {column})"


def month_bounds(year: int, month: int) -> tuple[str, str]:
    """返回指定月份左闭右开的日期边界。"""
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return start.isoformat(), end.isoformat()


def previous_month(year: int, month: int) -> tuple[int, int]:
    """返回指定月份的上一个年月。"""
    return (year - 1, 12) if month == 1 else (year, month - 1)


def describe_question_scope(question: str) -> str:
    """从用户问题提取用于页面展示的年份、月份和区域口径。"""
    normalized = re.sub(r"\s+", "", question)
    year_match = re.search(r"(20\d{2})年", normalized)
    month_match = re.search(r"(\d{1,2})月", normalized)
    district_matches = re.findall(r"([\u4e00-\u9fa5]{2,8}(?:新区|区))", normalized)
    cleaned_districts = [
        item.lstrip("年月在于")
        for item in district_matches
    ]
    district = next(
        (
            item
            for item in cleaned_districts
            if "哪个" not in item and not item.startswith("各")
        ),
        None,
    )

    parts: list[str] = []
    if year_match and month_match:
        parts.append(f"{year_match.group(1)}年{int(month_match.group(1))}月")
    elif year_match:
        parts.append(f"{year_match.group(1)}年度（全年）")
    else:
        parts.append("全库总计")
    if district:
        parts.append(f"指定区域：{district}")
    return " · ".join(parts)
