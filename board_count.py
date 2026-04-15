"""
看板进出板数统计逻辑

各厂区规则：
- SMT:
    进板数 → 抓取「测试错误时间」
    出板数 → 抓取「维修完成时间」，采用夜班逻辑（20:00 ~ 次日 08:00）
    WIP   = 进板数 - 出板数
- 电子厂:
    进板数 → 抓取「测试错误时间」
    出板数 → 抓取「维修时间」
    WIP   = 进板数 - 出板数
- 系统厂:
    进板数 → 抓取「不良时间」
    出板数 → 抓取「维修时间」
    WIP   = 进板数 - 出板数
"""

import pandas as pd
from datetime import datetime, time, timedelta


# 夜班时段：当日 20:00 → 次日 08:00
NIGHT_SHIFT_START = time(20, 0)
NIGHT_SHIFT_END = time(8, 0)


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

def _to_datetime_series(series: pd.Series) -> pd.Series:
    """将列统一转换为 datetime，无法转换的置 NaT。"""
    return pd.to_datetime(series, errors="coerce")


def _in_night_shift(dt: datetime) -> bool:
    """判断某时刻是否属于夜班（20:00 ~ 次日 08:00）。"""
    if pd.isna(dt):
        return False
    t = dt.time()
    return t >= NIGHT_SHIFT_START or t < NIGHT_SHIFT_END


def _count_by_column(
    df: pd.DataFrame,
    col: str,
    start: datetime,
    end: datetime,
    night_shift_only: bool = False,
) -> int:
    """
    统计 df[col] 落在 [start, end) 区间内的行数。

    Parameters
    ----------
    df              : 数据表
    col             : 时间列名
    start / end     : 统计时间窗口（左闭右开）
    night_shift_only: True 时只统计夜班时段内的记录
    """
    if col not in df.columns:
        return 0

    ts = _to_datetime_series(df[col])
    mask = (ts >= start) & (ts < end)

    if night_shift_only:
        mask &= ts.apply(_in_night_shift)

    return int(mask.sum())


# ---------------------------------------------------------------------------
# 各厂区统计函数
# ---------------------------------------------------------------------------

def get_smt_counts(df: pd.DataFrame, start: datetime, end: datetime) -> dict:
    """
    SMT 看板计数
    - 进板数：「测试错误时间」落在统计窗口内的记录数
    - 出板数：「维修完成时间」落在统计窗口内且属于夜班时段的记录数
    - WIP   = 进板数 - 出板数
    """
    boards_in = _count_by_column(df, "测试错误时间", start, end)
    boards_out = _count_by_column(df, "维修完成时间", start, end, night_shift_only=True)
    return {
        "进板数": boards_in,
        "出板数": boards_out,
        "WIP": boards_in - boards_out,
    }


def get_electronics_factory_counts(df: pd.DataFrame, start: datetime, end: datetime) -> dict:
    """
    电子厂看板计数
    - 进板数：「测试错误时间」落在统计窗口内的记录数
    - 出板数：「维修时间」落在统计窗口内的记录数
    - WIP   = 进板数 - 出板数
    """
    boards_in = _count_by_column(df, "测试错误时间", start, end)
    boards_out = _count_by_column(df, "维修时间", start, end)
    return {
        "进板数": boards_in,
        "出板数": boards_out,
        "WIP": boards_in - boards_out,
    }


def get_system_factory_counts(df: pd.DataFrame, start: datetime, end: datetime) -> dict:
    """
    系统厂看板计数
    - 进板数：「不良时间」落在统计窗口内的记录数
    - 出板数：「维修时间」落在统计窗口内的记录数
    - WIP   = 进板数 - 出板数
    """
    boards_in = _count_by_column(df, "不良时间", start, end)
    boards_out = _count_by_column(df, "维修时间", start, end)
    return {
        "进板数": boards_in,
        "出板数": boards_out,
        "WIP": boards_in - boards_out,
    }


# ---------------------------------------------------------------------------
# 统一入口
# ---------------------------------------------------------------------------

FACTORY_HANDLERS = {
    "SMT": get_smt_counts,
    "电子厂": get_electronics_factory_counts,
    "系统厂": get_system_factory_counts,
}


def get_board_counts(
    df: pd.DataFrame,
    factory_type: str,
    start: datetime,
    end: datetime,
) -> dict:
    """
    统一入口：根据厂区类型返回 {进板数, 出板数, WIP}。

    Parameters
    ----------
    df           : 包含各时间字段的 DataFrame
    factory_type : 'SMT' | '电子厂' | '系统厂'
    start        : 统计窗口开始时间（含）
    end          : 统计窗口结束时间（不含）
    """
    if factory_type not in FACTORY_HANDLERS:
        raise ValueError(
            f"未知厂区类型：{factory_type!r}，可选值：{list(FACTORY_HANDLERS)}"
        )
    return FACTORY_HANDLERS[factory_type](df, start, end)
