"""توليد بيانات اصطناعية موسومة لمجموعات الحجاج والفنادق والحافلات.

كل القيم وهمية ومولّدة من بذرة عشوائية ثابتة؛ لا تمثل شركة أو موسمًا حقيقيًا.
"""
import json
import math
import random
from dataclasses import dataclass, asdict, field

BUS_CAPACITY = 50          # مقعد لكل حافلة
BUS_COST_PER_DAY = 900     # ريال لكل حافلة في اليوم (افتراض اصطناعي)
NEAR_LIMIT_MIN = 12        # الحد الأقصى لزمن الوصول للمجموعات عالية الخطورة (دقيقة)
HIGH_RISK = 0.5            # عتبة تصنيف المجموعة عالية الخطورة


@dataclass
class Group:
    gid: str
    size: int              # عدد أفراد المجموعة (لا تُفرَّق)
    wheelchair: int        # عدد مستخدمي الكراسي المتحركة (يحتاجون أسرّة مهيأة)
    elderly_share: float   # نسبة من أعمارهم 60 فأكثر
    risk: float            # درجة خطورة اصطناعية بين 0 و1 (بديل عن مخرج نموذج التنبؤ)


@dataclass
class Hotel:
    hid: str
    beds: int              # السعة الكلية
    accessible_beds: int   # أسرّة مهيأة لذوي الإعاقة الحركية
    price: int             # ريال لكل سرير في الليلة
    minutes_to_haram: int  # زمن الوصول بالحافلة


@dataclass
class Instance:
    seed: int
    groups: list = field(default_factory=list)
    hotels: list = field(default_factory=list)
    fleet: int = 0         # عدد الحافلات المتاحة

    @property
    def pilgrims(self):
        return sum(g.size for g in self.groups)

    def to_json(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"seed": self.seed, "fleet": self.fleet,
                       "groups": [asdict(g) for g in self.groups],
                       "hotels": [asdict(h) for h in self.hotels]},
                      f, ensure_ascii=False, indent=2)


def generate(seed: int, n_groups: int = 40) -> Instance:
    rng = random.Random(seed)
    groups = []
    for i in range(n_groups):
        size = rng.randint(4, 14)
        elderly = round(rng.betavariate(2, 3), 2)
        wheelchair = sum(rng.random() < 0.06 for _ in range(size))
        risk = 0.6 * elderly + (0.2 if wheelchair else 0.0) + rng.gauss(0, 0.08)
        groups.append(Group(f"G{i+1:02d}", size, wheelchair, elderly,
                            round(min(1.0, max(0.0, risk)), 2)))

    total = sum(g.size for g in groups)
    total_wc = sum(g.wheelchair for g in groups)
    # خمسة فنادق: الأقرب أغلى؛ السعة الكلية تزيد 15% على عدد الحجاج
    profile = [(5, 230), (8, 190), (12, 155), (18, 125), (25, 100)]
    shares = [0.17, 0.20, 0.23, 0.22, 0.18]
    hotels = []
    for k, ((minutes, price), share) in enumerate(zip(profile, shares)):
        beds = math.ceil(total * 1.15 * share)
        acc = max(2, math.ceil((total_wc + 4) * 1.3 * share))
        hotels.append(Hotel(f"H{k+1}", beds, acc,
                            price + rng.randint(-10, 10), minutes))

    fleet = math.ceil(total / BUS_CAPACITY) + 3
    return Instance(seed, groups, hotels, fleet)
