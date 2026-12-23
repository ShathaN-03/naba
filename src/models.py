"""طرق التوزيع الثلاث المقارنة:

A  توزيع يدوي بقاعدة بسيطة، ثم إصلاح يدوي عند الطارئ.
B  توزيع محسَّن مرة واحدة (خطة ثابتة)، ثم تنبيه وإصلاح يدوي عند الطارئ.
C  توزيع محسَّن، ثم إعادة تخطيط تكيفي مراعية للمخاطر ولاستقرار الحجوزات.

الخطة: assign = {رقم المجموعة: رقم الفندق أو None}، buses = {رقم الفندق: عدد الحافلات}.
في كل الطرق تُعرض الخطة البديلة على المشرف ولا تُنفَّذ تلقائيًا؛ هنا نحسب الخطة المقترحة فقط.
"""
import math
import time
from ortools.sat.python import cp_model

from .data import BUS_CAPACITY, BUS_COST_PER_DAY, NEAR_LIMIT_MIN, HIGH_RISK

# أوزان دالة الهدف (ريال مكافئ). تُثبَّت قبل التجربة ولا تُعدَّل بعد رؤية النتائج.
W_UNASSIGNED = 100_000   # لكل مجموعة بلا سكن (يجعل السكن قيدًا شبه إلزامي)
W_NO_SEAT = 5_000        # لكل حاج بلا مقعد حافلة
W_FAR_HIGH_RISK = 400    # لكل حاج عالي الخطورة يُسكَّن أبعد من NEAR_LIMIT_MIN
W_RISK_MINUTE = 2        # لكل (حاج × دقيقة × درجة خطورة)
W_MOVED = 300            # لكل حاج يتغير فندقه عن الخطة السابقة (استقرار الحجوزات)


# ------------------------------------------------------------------ التحسين

def optimize(inst, base=None, time_limit=10.0, seed=0):
    """يحل نموذج CP-SAT. إن مُرِّرت خطة سابقة base أُضيفت عقوبة التغيير."""
    m = cp_model.CpModel()
    G, H = inst.groups, inst.hotels
    x = {(g.gid, h.hid): m.NewBoolVar(f"x_{g.gid}_{h.hid}") for g in G for h in H}
    un = {g.gid: m.NewBoolVar(f"un_{g.gid}") for g in G}
    bus = {h.hid: m.NewIntVar(0, inst.fleet, f"bus_{h.hid}") for h in H}
    noseat = {h.hid: m.NewIntVar(0, inst.pilgrims, f"ns_{h.hid}") for h in H}

    for g in G:  # المجموعة تُسكَّن كاملة في فندق واحد أو تُعلَّم بلا سكن
        m.AddExactlyOne([x[g.gid, h.hid] for h in H] + [un[g.gid]])
    for h in H:
        load = sum(g.size * x[g.gid, h.hid] for g in G)
        m.Add(load <= h.beds)
        m.Add(sum(g.wheelchair * x[g.gid, h.hid] for g in G) <= h.accessible_beds)
        m.Add(bus[h.hid] * BUS_CAPACITY + noseat[h.hid] >= load)
    m.Add(sum(bus.values()) <= inst.fleet)

    obj = []
    for g in G:
        obj.append(W_UNASSIGNED * un[g.gid])
        for h in H:
            c = g.size * h.price
            c += int(round(W_RISK_MINUTE * g.size * g.risk * h.minutes_to_haram))
            if g.risk >= HIGH_RISK and h.minutes_to_haram > NEAR_LIMIT_MIN:
                c += W_FAR_HIGH_RISK * g.size
            if base is not None and base["assign"].get(g.gid) not in (None, h.hid):
                c += W_MOVED * g.size
            obj.append(c * x[g.gid, h.hid])
    for h in H:
        obj.append(BUS_COST_PER_DAY * bus[h.hid] + W_NO_SEAT * noseat[h.hid])
    m.Minimize(sum(obj))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.random_seed = seed
    solver.parameters.num_workers = 1   # حتمية النتائج
    t0 = time.perf_counter()
    status = solver.Solve(m)
    elapsed = time.perf_counter() - t0
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError("لم يُعثر على حل ممكن")
    assign = {g.gid: next((h.hid for h in H if solver.Value(x[g.gid, h.hid])), None)
              for g in G}
    buses = {h.hid: solver.Value(bus[h.hid]) for h in H}
    return {"assign": assign, "buses": buses, "seconds": elapsed,
            "optimal": status == cp_model.OPTIMAL,
            "gap": _gap(solver)}


def _gap(solver):
    best, bound = solver.ObjectiveValue(), solver.BestObjectiveBound()
    return 0.0 if best == 0 else abs(best - bound) / abs(best)


# ------------------------------------------------------------------ القاعدة اليدوية

def _fits(inst, assign, g, h):
    load = sum(x.size for x in inst.groups if assign.get(x.gid) == h.hid)
    wc = sum(x.wheelchair for x in inst.groups if assign.get(x.gid) == h.hid)
    return load + g.size <= h.beds and wc + g.wheelchair <= h.accessible_beds


def _manual_buses(inst, assign):
    """حافلات بقدر الحاجة لكل فندق؛ عند نقص الأسطول تُسحب حافلة من الفندق الأكثر حافلات."""
    need = {h.hid: math.ceil(sum(g.size for g in inst.groups
                                 if assign.get(g.gid) == h.hid) / BUS_CAPACITY)
            for h in inst.hotels}
    while sum(need.values()) > inst.fleet:
        top = max(need, key=need.get)
        need[top] -= 1
    return need


def manual_plan(inst):
    """قاعدة يدوية شائعة: الأكبر أولًا، ثم أرخص فندق فيه مكان."""
    t0 = time.perf_counter()
    assign, order = {}, []
    hotels = sorted(inst.hotels, key=lambda h: h.price)
    for g in sorted(inst.groups, key=lambda g: -g.size):
        h = next((h for h in hotels if _fits(inst, assign, g, h)), None)
        assign[g.gid] = h.hid if h else None
        order.append(g.gid)
    return {"assign": assign, "buses": _manual_buses(inst, assign),
            "seconds": time.perf_counter() - t0, "order": order}


def manual_repair(inst, plan):
    """إصلاح يدوي بعد الطارئ: تُخرج آخر الحجوزات من الفندق المتجاوز وتُنقل لأرخص فندق فيه مكان."""
    t0 = time.perf_counter()
    assign = dict(plan["assign"])
    order = plan.get("order") or sorted(assign)
    hotels = sorted(inst.hotels, key=lambda h: h.price)
    byid = {g.gid: g for g in inst.groups}
    evicted = []
    for h in inst.hotels:
        members = [gid for gid in order if assign.get(gid) == h.hid]
        while members and not _hotel_ok(inst, assign, h):
            gid = members.pop()
            assign[gid] = None
            evicted.append(gid)
    for gid in evicted:
        g = byid[gid]
        h = next((h for h in hotels if _fits(inst, assign, g, h)), None)
        assign[gid] = h.hid if h else None
    return {"assign": assign, "buses": _manual_buses(inst, assign),
            "seconds": time.perf_counter() - t0, "order": order}


def _hotel_ok(inst, assign, h):
    load = sum(g.size for g in inst.groups if assign.get(g.gid) == h.hid)
    wc = sum(g.wheelchair for g in inst.groups if assign.get(g.gid) == h.hid)
    return load <= h.beds and wc <= h.accessible_beds
