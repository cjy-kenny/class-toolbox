"""通用工具函数与业务异常定义。

本模块不依赖 Qt，可在服务层、测试与界面层之间自由复用。
"""
import csv
import hashlib
from datetime import date, datetime, timedelta

DATE_FORMAT = "%Y-%m-%d"


class AppError(Exception):
    """业务异常：异常信息为面向用户的简体中文提示。"""


def now_str() -> str:
    """当前时间字符串（YYYY-MM-DD HH:MM:SS），用于 created_at 等字段。"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_str() -> str:
    """今天日期字符串（YYYY-MM-DD）。"""
    return date.today().isoformat()


def parse_date(text) -> date:
    """解析 YYYY-MM-DD 日期，失败抛出中文 AppError。"""
    try:
        return datetime.strptime(str(text).strip(), DATE_FORMAT).date()
    except (ValueError, TypeError) as exc:
        raise AppError(f"日期格式不正确：「{text}」（应为 YYYY-MM-DD）") from exc


def remaining_days(target_date_str: str) -> int:
    """目标日期距今天的天数：未来为正数，当天为 0，已过期为负数。"""
    return (parse_date(target_date_str) - date.today()).days


def remaining_text(days: int) -> str:
    """把剩余天数转成中文描述。"""
    if days > 0:
        return f"还有 {days} 天"
    if days == 0:
        return "就是今天"
    return f"已结束 {-days} 天"


def week_dates_of(day: date) -> list:
    """返回 day 所在周（周一至周日）的 7 个日期列表。"""
    monday = day - timedelta(days=day.weekday())
    return [monday + timedelta(days=i) for i in range(7)]


def sha256_hex(text: str) -> str:
    """本地密码校验用摘要（MVP 仅作简单本地校验，不做加密承诺）。"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_csv_rows(path: str) -> list:
    """读取 CSV 文件，自动尝试 utf-8-sig / gbk 编码，返回二维列表。"""
    last_exc = None
    for encoding in ("utf-8-sig", "gbk"):
        try:
            with open(path, "r", encoding=encoding, newline="") as f:
                return list(csv.reader(f))
        except UnicodeDecodeError as exc:
            last_exc = exc
        except OSError as exc:
            raise AppError(f"无法读取文件：{exc}") from exc
    raise AppError("CSV 文件编码无法识别，请另存为 UTF-8 或 GBK 编码后重试。") from last_exc


def write_csv(path: str, header: list, rows: list) -> None:
    """写出 CSV 文件（utf-8-sig 编码，Excel 可直接打开不乱码）。"""
    try:
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
    except OSError as exc:
        raise AppError(f"无法写入文件：{exc}\n请确认目标位置未被占用且可写。") from exc
