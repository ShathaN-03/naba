"""يولّد حالة اصطناعية واحدة ويحفظها JSON للاطلاع.

الاستخدام:
    python generate_data.py --seed 42
"""
import argparse
from pathlib import Path

from src.data import generate

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=42)
ap.add_argument("--groups", type=int, default=40)
a = ap.parse_args()

Path("data").mkdir(exist_ok=True)
inst = generate(a.seed, a.groups)
path = Path("data") / f"instance_seed{a.seed}.json"
inst.to_json(path)
print(f"{path}: {len(inst.groups)} مجموعة، {inst.pilgrims} حاجًا، "
      f"{len(inst.hotels)} فنادق، {inst.fleet} حافلة")
