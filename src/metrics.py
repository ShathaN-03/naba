"""مقاييس التقييم. التعريفات نفسها المذكورة في مصفوفة التقييم (نموذج اليوم 3، س2)."""
from .data import BUS_CAPACITY, BUS_COST_PER_DAY, NEAR_LIMIT_MIN, HIGH_RISK


def evaluate(inst, plan, before=None):
    H = {h.hid: h for h in inst.hotels}
    total = inst.pilgrims
    unassigned = sum(g.size for g in inst.groups if plan["assign"].get(g.gid) is None)
    no_seat = 0
    for h in inst.hotels:
        load = sum(g.size for g in inst.groups if plan["assign"].get(g.gid) == h.hid)
        no_seat += max(0, load - plan["buses"].get(h.hid, 0) * BUS_CAPACITY)

    hr = [g for g in inst.groups if g.risk >= HIGH_RISK]
    hr_total = sum(g.size for g in hr)
    hr_near = sum(g.size for g in hr if plan["assign"].get(g.gid)
                  and H[plan["assign"][g.gid]].minutes_to_haram <= NEAR_LIMIT_MIN)

    assigned = [g for g in inst.groups if plan["assign"].get(g.gid)]
    w = sum(g.size * g.risk for g in assigned)
    risk_minutes = (sum(g.size * g.risk * H[plan["assign"][g.gid]].minutes_to_haram
                        for g in assigned) / w) if w else 0.0

    cost = sum(g.size * H[plan["assign"][g.gid]].price for g in assigned)
    cost += BUS_COST_PER_DAY * sum(plan["buses"].values())

    moved = 0
    if before is not None:
        moved = sum(g.size for g in inst.groups
                    if before["assign"].get(g.gid) is not None
                    and plan["assign"].get(g.gid) != before["assign"].get(g.gid))

    return {
        # قيد إلزامي: كل حاج له سرير ومقعد حافلة ومجموعته غير مفرّقة (الهدف 100%)
        "hard_ok_pct": 100 * (1 - (unassigned + no_seat) / total),
        "unassigned_pilgrims": unassigned,
        "no_seat_pilgrims": no_seat,
        # قيد مرن: عالي الخطورة يُسكَّن ضمن NEAR_LIMIT_MIN دقيقة (هدف أولي ≥95%)
        "soft_ok_pct": 100 * hr_near / hr_total if hr_total else 100.0,
        "cost_per_pilgrim": cost / total,
        "risk_weighted_minutes": risk_minutes,
        "moved_pct": 100 * moved / total,
        "seconds": plan["seconds"],
    }
