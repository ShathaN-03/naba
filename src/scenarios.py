"""الطوارئ المحاكاة. يُطبَّق الطارئ نفسه على الطرق الثلاث في كل تكرار."""
import copy
import random


def room_shortage(inst, seed):
    """نقص غرف: فندق من الثلاثة الأقرب يفقد 30–40% من أسرّته (صيانة أو إلغاء حجز)."""
    rng = random.Random(seed * 7919 + 1)
    new = copy.deepcopy(inst)
    h = rng.choice(new.hotels[:3])
    cut = rng.uniform(0.30, 0.40)
    h.beds = int(h.beds * (1 - cut))
    h.accessible_beds = int(h.accessible_beds * (1 - cut))
    return new, f"نقص {cut:.0%} من أسرّة {h.hid}"


def bus_breakdown(inst, seed):
    """تعطل حافلات: يخرج 3 من الأسطول."""
    new = copy.deepcopy(inst)
    new.fleet -= 3
    return new, "تعطل 3 حافلات"


SCENARIOS = {"room_shortage": room_shortage, "bus_breakdown": bus_breakdown}
