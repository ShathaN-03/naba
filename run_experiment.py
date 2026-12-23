"""تشغيل المقارنة A/B/C على تكرارات اصطناعية وحفظ النتائج.

الاستخدام:
    python run_experiment.py --reps 30 --time-limit 10
"""
import argparse
import csv
import json
import platform
import statistics as st
from pathlib import Path

import ortools

from src.data import generate
from src.models import optimize, manual_plan, manual_repair
from src.metrics import evaluate
from src.scenarios import SCENARIOS

METHODS = {"A": "يدوي + إصلاح يدوي",
           "B": "تحسين ثابت + تنبيه وإصلاح يدوي",
           "C": "تحسين تكيفي + بدائل للاعتماد البشري"}
KEYS = ["hard_ok_pct", "unassigned_pilgrims", "no_seat_pilgrims", "soft_ok_pct",
        "cost_per_pilgrim", "risk_weighted_minutes", "moved_pct", "seconds"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=30)
    ap.add_argument("--first-seed", type=int, default=1)
    ap.add_argument("--time-limit", type=float, default=10.0)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(exist_ok=True)

    rows = []
    for seed in range(a.first_seed, a.first_seed + a.reps):
        inst = generate(seed)
        base = {"A": manual_plan(inst),
                "B": optimize(inst, time_limit=a.time_limit, seed=seed)}
        base["C"] = base["B"]  # B وC يبدآن من الخطة المحسَّنة نفسها
        for m in "AB":
            rows.append({"seed": seed, "scenario": "baseline", "method": m,
                         **evaluate(inst, base[m])})
        for sname, fn in SCENARIOS.items():
            dinst, desc = fn(inst, seed)
            plans = {"A": manual_repair(dinst, base["A"]),
                     "B": manual_repair(dinst, base["B"]),
                     "C": optimize(dinst, base=base["C"], time_limit=a.time_limit, seed=seed)}
            for m, p in plans.items():
                rows.append({"seed": seed, "scenario": sname, "method": m,
                             "event": desc, **evaluate(dinst, p, before=base[m])})
        print(f"seed {seed} done")

    with open(out / "raw.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["seed", "scenario", "method", "event"] + KEYS)
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v)
                        for k, v in r.items()})

    summary = []
    for sname in ["baseline"] + list(SCENARIOS):
        for m in "ABC":
            sub = [r for r in rows if r["scenario"] == sname and r["method"] == m]
            if not sub:
                continue
            s = {"scenario": sname, "method": m, "n": len(sub)}
            for k in KEYS:
                vals = [r[k] for r in sub]
                s[k + "_mean"] = round(st.mean(vals), 3)
                s[k + "_sd"] = round(st.stdev(vals), 3) if len(vals) > 1 else 0.0
            summary.append(s)
    with open(out / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)

    with open(out / "run_info.json", "w", encoding="utf-8") as f:
        json.dump({"reps": a.reps, "first_seed": a.first_seed,
                   "time_limit_s": a.time_limit, "python": platform.python_version(),
                   "ortools": ortools.__version__, "machine": platform.machine()},
                  f, ensure_ascii=False, indent=2)
    write_markdown(summary, out / "summary.md")


def write_markdown(summary, path):
    names = {"baseline": "قبل الطارئ", "room_shortage": "نقص غرف",
             "bus_breakdown": "تعطل حافلات"}
    lines = ["| الحالة | الطريقة | القيود الإلزامية % | بلا سكن | بلا مقعد | "
             "عالي الخطورة قريب % | التكلفة/حاج (ريال) | دقائق موزونة بالخطورة | "
             "حجوزات معدلة % | زمن الحل (ث) |",
             "|" + "---|" * 10]
    f = lambda s, k, d=1: f"{s[k+'_mean']:.{d}f} ± {s[k+'_sd']:.{d}f}"
    for s in summary:
        lines.append(f"| {names[s['scenario']]} | {s['method']} | {f(s,'hard_ok_pct')} | "
                     f"{f(s,'unassigned_pilgrims')} | {f(s,'no_seat_pilgrims')} | "
                     f"{f(s,'soft_ok_pct')} | {f(s,'cost_per_pilgrim',0)} | "
                     f"{f(s,'risk_weighted_minutes')} | {f(s,'moved_pct')} | "
                     f"{f(s,'seconds',2)} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
