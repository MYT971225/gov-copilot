"""提供 SQL 查询的结构化安全校验，并为缺少限制的查询补充 LIMIT。"""

from collections.abc import Collection
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class SQLValidationResult:
    """表示 SQL 校验后的状态、安全 SQL 和错误信息。"""

    is_valid: bool
    sql: str
    error_message: str | None = None


class SQLValidator:
    """仅允许针对白名单表执行单条、受限的 SELECT 查询。"""

    _FORBIDDEN_KEYWORDS = re.compile(
        r"\b(DELETE|UPDATE|INSERT|DROP|ALTER|TRUNCATE|CREATE|REPLACE|"
        r"GRANT|REVOKE|CALL|EXEC|MERGE|ATTACH|DETACH|PRAGMA)\b",
        re.IGNORECASE,
    )
    _DANGEROUS_SELECT = re.compile(
        r"\b(FOR\s+UPDATE|LOCK\s+IN\s+SHARE\s+MODE|"
        r"INTO\s+OUTFILE|INTO\s+DUMPFILE)\b",
        re.IGNORECASE,
    )
    _COMMENT_PATTERN = re.compile(r"(--|#|/\*)")
    _TABLE_PATTERN = re.compile(
        r"\b(?:FROM|JOIN)\s+`?([a-zA-Z_][\w.]*)`?",
        re.IGNORECASE,
    )
    _FROM_CLAUSE_PATTERN = re.compile(
        r"\bFROM\b(.*?)(?=\bWHERE\b|\bGROUP\s+BY\b|\bORDER\s+BY\b|"
        r"\bHAVING\b|\bLIMIT\b|\bUNION\b|$)",
        re.IGNORECASE | re.DOTALL,
    )
    _LIMIT_KEYWORD_PATTERN = re.compile(r"\bLIMIT\b", re.IGNORECASE)
    _TRAILING_LIMIT_PATTERN = re.compile(
        r"\bLIMIT\s+(\d+)(?:\s+OFFSET\s+\d+)?\s*$",
        re.IGNORECASE,
    )

    def __init__(
        self,
        allowed_tables: Collection[str],
        max_rows: int = 500,
        default_limit: int = 100,
    ) -> None:
        """设置表白名单、最大行数和自动补充的默认行数。"""
        normalized_tables = {
            table.strip().strip("`").lower()
            for table in allowed_tables
            if table.strip()
        }
        if not normalized_tables:
            raise ValueError("allowed_tables 不能为空。")
        if max_rows <= 0:
            raise ValueError("max_rows 必须大于 0。")
        if default_limit <= 0 or default_limit > max_rows:
            raise ValueError("default_limit 必须大于 0 且不能超过 max_rows。")

        self.allowed_tables = normalized_tables
        self.max_rows = max_rows
        self.default_limit = default_limit

    @staticmethod
    def _mask_string_literals(sql: str) -> str:
        """隐藏字符串内容，避免把字符串中的关键字误判为 SQL 指令。"""
        characters = list(sql)
        quote: str | None = None
        index = 0
        while index < len(characters):
            character = characters[index]
            if quote is None and character in {"'", '"'}:
                quote = character
                index += 1
                continue
            if quote is not None:
                if character == "\\":
                    characters[index] = " "
                    if index + 1 < len(characters):
                        characters[index + 1] = " "
                    index += 2
                    continue
                if character == quote:
                    if index + 1 < len(characters) and characters[index + 1] == quote:
                        characters[index] = " "
                        characters[index + 1] = " "
                        index += 2
                        continue
                    quote = None
                else:
                    characters[index] = " "
            index += 1
        return "".join(characters)

    @staticmethod
    def _has_unquoted_semicolon(sql: str) -> bool:
        """判断 SQL 主体中是否存在字符串之外的分号。"""
        quote: str | None = None
        index = 0
        while index < len(sql):
            character = sql[index]
            if quote is None:
                if character in {"'", '"', "`"}:
                    quote = character
                elif character == ";":
                    return True
            elif character == "\\":
                index += 1
            elif character == quote:
                if index + 1 < len(sql) and sql[index + 1] == quote:
                    index += 1
                else:
                    quote = None
            index += 1
        return False

    @staticmethod
    def _invalid(sql: str, message: str) -> SQLValidationResult:
        """创建统一格式的失败结果。"""
        return SQLValidationResult(False, sql, message)

    def validate(self, sql: str) -> SQLValidationResult:
        """校验 SQL；成功时返回原 SQL 或自动补充 LIMIT 后的安全 SQL。"""
        normalized_sql = sql.strip()
        if not normalized_sql:
            return self._invalid(normalized_sql, "SQL 不能为空。")

        body = normalized_sql[:-1].rstrip() if normalized_sql.endswith(";") else normalized_sql
        if self._has_unquoted_semicolon(body):
            return self._invalid(normalized_sql, "禁止执行多条 SQL 语句。")

        masked_body = self._mask_string_literals(body)
        if self._COMMENT_PATTERN.search(masked_body):
            return self._invalid(normalized_sql, "禁止在 SQL 中使用注释。")
        if not re.match(r"^SELECT\b", masked_body, re.IGNORECASE):
            return self._invalid(normalized_sql, "只允许执行 SELECT 查询。")
        if self._FORBIDDEN_KEYWORDS.search(masked_body):
            return self._invalid(normalized_sql, "SQL 包含禁止使用的危险关键字。")
        if self._DANGEROUS_SELECT.search(masked_body):
            return self._invalid(normalized_sql, "SQL 包含可能修改或导出数据的危险语法。")

        referenced_tables = {
            table.lower() for table in self._TABLE_PATTERN.findall(masked_body)
        }
        if not referenced_tables:
            return self._invalid(normalized_sql, "SQL 必须查询白名单中的数据表。")

        for from_clause in self._FROM_CLAUSE_PATTERN.findall(masked_body):
            if "," in from_clause:
                return self._invalid(normalized_sql, "多表查询请使用 JOIN，不允许逗号连接表。")

        unknown_tables = referenced_tables - self.allowed_tables
        if unknown_tables:
            names = ", ".join(sorted(unknown_tables))
            return self._invalid(normalized_sql, f"SQL 查询了非白名单表：{names}。")

        limit_match = self._TRAILING_LIMIT_PATTERN.search(masked_body)
        if limit_match is None:
            if self._LIMIT_KEYWORD_PATTERN.search(masked_body):
                return self._invalid(normalized_sql, "LIMIT 语法无效或不在 SQL 末尾。")
            safe_sql = f"{body}\nLIMIT {self.default_limit};"
            return SQLValidationResult(True, safe_sql)

        if int(limit_match.group(1)) > self.max_rows:
            return self._invalid(
                normalized_sql,
                f"SQL 返回行数不能超过 {self.max_rows}。",
            )

        return SQLValidationResult(True, f"{body};")
