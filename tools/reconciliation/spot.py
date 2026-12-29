"""单笔现货限价买单终态，手续费按收到的基础币扣除。"""
from decimal import Decimal, localcontext


def amount(value):
    if not isinstance(value, str) or len(value) > 32:
        raise ValueError("金额请用十进制字符串")
    whole, _, fraction = value.partition(".")
    if not whole.isascii() or not whole.isdigit() or len(fraction) > 12:
        raise ValueError("金额需非负且最多 12 位小数")
    if fraction and (not fraction.isascii() or not fraction.isdigit()):
        raise ValueError("小数格式错误")
    return Decimal(value)


def reconcile(order):
    with localcontext() as ctx:
        ctx.prec = 110
        qty, limit, start, rate = (amount(order[k]) for k in ("qty", "limit", "start_quote", "fee_rate"))
        if not qty or not limit or rate >= 1 or start < qty * limit:
            raise ValueError("委托数量、价格、费率或初始余额不合法")
        if not isinstance(order["fills"], list) or not isinstance(order["actual"], dict):
            raise ValueError("fills 必须是数组，actual 必须是对象")
        seen = set()
        filled = cost = Decimal(0)
        errors = []
        for trade in order["fills"]:
            tid = trade["id"]
            if not isinstance(tid, str) or not tid.strip() or tid in seen:
                return ["成交 ID 为空或重复"]
            seen.add(tid)
            price, size = amount(trade["price"]), amount(trade["qty"])
            if not price or not size or price > limit:
                errors.append("成交数量或价格无效，检查限价")
            filled += size
            cost += price * size
        if filled > qty:
            errors.append("累计成交超过委托数量")
        expected = {"filled": filled, "canceled": qty - filled, "fee_base": filled * rate,
                    "received_base": filled * (1 - rate), "available_quote": start - cost,
                    "frozen_quote": Decimal(0)}
        for field, value in expected.items():
            if amount(order["actual"][field]) != value:
                errors.append(f"{field} 预期 {value:f}，实际 {order['actual'][field]}")
        return errors
