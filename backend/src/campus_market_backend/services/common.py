"""服务层通用查询工具。"""


def like_pattern(term: str) -> str:
    """转义 LIKE 通配符，避免用户输入中的 % 和 _ 被当作通配符。"""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
