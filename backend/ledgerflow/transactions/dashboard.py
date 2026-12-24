"""财务看板。以账单当前分类和收支方向统计，金额按十进制累计。"""
from calendar import monthrange
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Context, Decimal, ROUND_HALF_UP, localcontext
from heapq import heappush, heappushpop, nsmallest
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from ledgerflow.transactions.models import DeduplicatedTransaction as Bill
from ledgerflow.transactions.service import visible_bills_in_period

DAY = timedelta(days=1)
ZERO = Decimal(0)


def periods(month: str | None, year: int | None, start: date | None, end: date | None):
    if sum([month is not None, year is not None, start is not None or end is not None]) > 1:
        raise ValueError("月份、年份、自定义区间只能选择一种")
    if start or end:
        if not start or not end or start > end:
            raise ValueError("请同时填写起止日期，开始日期不能晚于结束日期")
        days = (end - start).days + 1
        if days > 3660 or start.toordinal() <= days:
            raise ValueError("区间最多 3660 天，且需能计算前一等长区间")
        return start, end, start - timedelta(days=days), start - DAY

    today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    if year is not None:
        start = date(year, 1, 1)
        end = today if year == today.year else date(year, 12, 31)
        previous = date(year - 1, 1, 1)
        last = min(end.day, monthrange(year - 1, end.month)[1])
        return start, end, previous, date(year - 1, end.month, last)

    start = date.fromisoformat(month + "-01") if month else today.replace(day=1)
    if start.year < 2:
        raise ValueError("请选择可计算上期的月份")
    end = start.replace(day=monthrange(start.year, start.month)[1])
    previous_end = start - DAY
    previous = previous_end.replace(day=1)
    if start <= today < end:
        end = today
        previous_end = previous.replace(day=min(today.day, previous_end.day))
    return start, end, previous, previous_end


def money(value: Decimal) -> str:
    # CSV 允许厘等更小单位，不能先把每天或各分类的金额舍入到分。
    places = max(2, -value.normalize().as_tuple().exponent)
    return f"{value:.{places}f}"


def rounded(value: Decimal) -> str:
    return f"{value:.2f}"


def compare(current: Decimal, previous: Decimal) -> dict:
    change = current - previous
    return {
        "previous_expense": money(previous),
        "change": money(change),
        "change_percent": rounded(change * 100 / previous) if previous else None,
    }


def trend(groups: dict) -> list[dict]:
    return [
        {"period": key, "income": money(values["收入"]), "expense": money(values["支出"])}
        for key, values in groups.items()
    ]


def dashboard(db: Session, user_id: int, start: date, end: date, previous: date, previous_end: date,
              platform: str | None) -> dict:
    # 本年同期与本年之间可能隔着几个月，不读取这段时间的流水。
    query = visible_bills_in_period(user_id, previous, end, platform).where(
        (Bill.transaction_time <= f"{previous_end} 23:59:59")
        | (Bill.transaction_time >= f"{start} 00:00:00")
    ).with_only_columns(
        Bill.id, Bill.transaction_time, Bill.direction, Bill.amount, Bill.category,
        Bill.merchant_name, Bill.counterparty,
    ).execution_options(yield_per=500)
    with localcontext() as context:
        context.rounding = ROUND_HALF_UP
        result = summarize(db.execute(query), start, end, context)
    return {
        "start_date": start, "end_date": end,
        "previous_start_date": previous, "previous_end_date": previous_end,
        **result,
    }


def summarize(rows, start: date, end: date, context: Context) -> dict:
    daily = {}
    monthly = {}
    for offset in range((end - start).days + 1):
        key = (start + timedelta(days=offset)).isoformat()
        daily[key] = defaultdict(Decimal)
        monthly.setdefault(key[:7], defaultdict(Decimal))

    totals = defaultdict(Decimal)
    categories = defaultdict(Decimal)
    prior = defaultdict(Decimal)
    counts = Counter()
    merchants = defaultdict(Decimal)
    largest = []
    for row in rows:
        day = row.transaction_time[:10]
        # 兼容长整数与长小数相加，并预留累加及百分比计算位数。
        context.prec = max(context.prec, 2 * len(row.amount) + 24)
        amount = Decimal(row.amount)
        if day not in daily:
            if row.direction == "支出":
                prior[row.category] += amount
            continue
        totals[row.direction] += amount
        daily[day][row.direction] += amount
        monthly[day[:7]][row.direction] += amount
        if row.direction == "支出":
            categories[row.category] += amount
            counts[row.category] += 1
            merchant = (row.merchant_name or "").strip() or row.counterparty.strip()
            merchants[merchant] += amount
            # 只保留前十笔，金额相同则优先时间较新、ID 较大的记录。
            entry = (amount, row.transaction_time, row.id, row.category, merchant)
            if len(largest) < 10:
                heappush(largest, entry)
            else:
                heappushpop(largest, entry)

    income, expense = totals["收入"], totals["支出"]
    # 保留仅上期出现的分类，以便展示降至零的支出。
    names = sorted(categories.keys() | prior.keys(), key=lambda k: (-categories.get(k, ZERO), k))
    return {
        "overview": {
            "income": money(income), "expense": money(expense),
            "balance": money(income - expense),
            "daily_average_expense": rounded(expense / len(daily)),
        },
        "daily": trend(daily),
        "monthly": trend(monthly),
        "comparison": compare(expense, sum(prior.values(), ZERO)),
        "categories": [
            {
                "category": name, "amount": money(categories[name]), "count": counts[name],
                "average": rounded(categories[name] / counts[name]) if counts[name] else None,
                "share_percent": rounded(categories[name] * 100 / expense) if expense else "0.00",
                "comparison": compare(categories[name], prior[name]),
            }
            for name in names
        ],
        "merchants": [
            {"name": name, "amount": money(amount)}
            for name, amount in nsmallest(10, merchants.items(), key=lambda item: (-item[1], item[0]))
        ],
        "largest_expenses": [
            {"id": bill_id, "transaction_time": time, "category": category,
             "merchant": merchant, "amount": money(amount)}
            for amount, time, bill_id, category, merchant in sorted(largest, reverse=True)
        ],
    }
