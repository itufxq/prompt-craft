#!/usr/bin/env python3
"""تحليل نتائج معايرة المصحّح. يعمل على ملف أحكام فقط، بلا أي اتصال بنموذج.

التنسيق (CSV برأس):
    pair_id,kind,correct,judge,run,verdict
    p01,defect,A,sonnet,1,A
    p01,defect,A,sonnet,2,A
    c01,control,none,sonnet,1,tie

kind: defect أو control. correct: A أو B أو none. verdict: A أو B أو tie.

الاستعمال:
    python3 analyze.py judgments.csv
    python3 analyze.py --self-test
"""

import csv
import math
import random
import sys
from collections import defaultdict

DEFECT_MIN_PASS = 16  # ≥16 من 20
DEFECT_MAX_FAIL = 13  # ≤13 = فشل
CONTROL_MAX_SIDE = 7  # لا جهة تفضل أكثر من 7 من 10
CONSISTENCY_MIN = 0.85
KAPPA_MIN = 0.6
DEFECT_PAIRS_MIN = 20  # أقل من هذا = «لا يُحكم» (الخطة، القسم 6)
CONTROL_PAIRS_MIN = 10
RUNS_REQUIRED = (1, 2, 3)  # الخطة، القسم 5
EXTERNAL = "gemini"  # مصحّح العائلة الثانية: التشغيل 1 وحده (سجل تعديلات الخطة، 4 ديسمبر)
EXPLORATORY = ("chatgpt",)  # يُعرض ولا يدخل الحكم


def binom_tail(k, n, p=0.5):
    """P(X ≥ k) لتوزيع ثنائي، بالحساب الدقيق."""
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))


def wilson(successes, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    margin = z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def kappa(pairs_a, pairs_b):
    """كابا كوهين على تصنيفات متطابقة المفاتيح (A/B/tie)."""
    keys = sorted(set(pairs_a) & set(pairs_b))
    if not keys:
        return None
    n = len(keys)
    cats = ["A", "B", "tie"]
    agree = sum(1 for k in keys if pairs_a[k] == pairs_b[k])
    po = agree / n
    pe = sum(
        (sum(1 for k in keys if pairs_a[k] == c) / n)
        * (sum(1 for k in keys if pairs_b[k] == c) / n)
        for c in cats
    )
    if pe == 1:
        return 1.0
    return (po - pe) / (1 - pe)


def load(path):
    rows = []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            row["run"] = int(row["run"])
            rows.append(row)
    return rows


def analyze(rows):
    defect = defaultdict(dict)  # (judge, run) -> {pair: verdict}
    control = defaultdict(dict)
    correct = {}
    for r in rows:
        key = (r["judge"], r["run"])
        bucket = defect if r["kind"] == "defect" else control
        bucket[key][r["pair_id"]] = r["verdict"]
        correct[r["pair_id"]] = r["correct"]

    report = []
    judges = sorted({j for j, _ in defect})
    runs = sorted({ru for _, ru in defect})

    accuracy = {}
    for j in judges:
        for ru in runs:
            pairs = defect[(j, ru)]
            if not pairs:
                continue
            hits = sum(1 for pid, v in pairs.items() if v == correct[pid])
            accuracy[(j, ru)] = (hits, len(pairs))
            lo, hi = wilson(hits, len(pairs))
            report.append(
                f"  دقة {j} تشغيل {ru}: {hits}/{len(pairs)} "
                f"(95%: {lo:.0%}–{hi:.0%}، p={binom_tail(hits, len(pairs)):.3f})"
            )

    control_summary = {}
    for j in judges:
        for ru in runs:
            pairs = control[(j, ru)]
            if not pairs:
                continue
            counts = defaultdict(int)
            for v in pairs.values():
                counts[v] += 1
            control_summary[(j, ru)] = counts
            report.append(
                f"  ضابط {j} تشغيل {ru}: A={counts['A']} B={counts['B']} "
                f"تعادل={counts['tie']} من {len(pairs)}"
            )

    # الثبات (الخطة، القسم 6): نفس الحكم على الأزواج كلها (عيب وضابط) بين تشغيلين.
    # ومع أكثر من تشغيلين يُعتمد أضعف زوج من التشغيلات.
    consistency = {}
    for j in judges:
        per_run = {ru: {**defect.get((j, ru), {}), **control.get((j, ru), {})} for ru in runs}
        worst = None
        for i, r1 in enumerate(runs):
            for r2 in runs[i + 1 :]:
                shared = set(per_run[r1]) & set(per_run[r2])
                if not shared:
                    continue
                same = sum(1 for pid in shared if per_run[r1][pid] == per_run[r2][pid])
                rate = same / len(shared)
                if worst is None or rate < worst[0]:
                    worst = (rate, same, len(shared), r1, r2)
        if worst:
            consistency[j] = worst[0]
            report.append(
                f"  ثبات {j}: {worst[1]}/{worst[2]} ({worst[0]:.0%}) بين تشغيلي {worst[3]} و{worst[4]}"
            )

    kappas = {}
    if len(judges) > 1:
        first = runs[0]
        for i, j1 in enumerate(judges):
            for j2 in judges[i + 1 :]:
                by_pos = [
                    {r["pair_id"]: r["pos"] for r in rows if r["judge"] == j and r["run"] == first and r.get("pos")}
                    for j in (j1, j2)
                ]
                if by_pos[0] and by_pos[1]:  # بحسب الموضع على الأزواج كلها
                    value = kappa(*by_pos)
                else:
                    value = kappa(defect[(j1, first)], defect[(j2, first)])
                if value is not None:
                    kappas[(j1, j2)] = value
                    report.append(f"  كابا {j1}×{j2}: {value:.2f}")

    return report, accuracy, control_summary, consistency, kappas


def verdict(accuracy, control_summary, consistency, kappas, judges):
    checks = []
    short = False
    judges = [j for j in judges if j not in EXPLORATORY]
    for j in judges:
        # مادة ناقصة: أي تشغيل من الثلاثة غائب أو دون 20 زوج عيب و10 ضابط
        for ru in (1,) if j == EXTERNAL else RUNS_REQUIRED:
            n_defect = accuracy.get((j, ru), (0, 0))[1]
            n_control = sum(control_summary.get((j, ru), {}).values())
            if n_defect < DEFECT_PAIRS_MIN or n_control < CONTROL_PAIRS_MIN:
                short = True
                checks.append((f"اكتمال {j} تشغيل {ru}", "المادة ناقصة"))
        first = (j, 1)
        if first not in accuracy:
            continue
        hits, n = accuracy[first]
        if n < DEFECT_PAIRS_MIN:
            checks.append((f"دقة {j}", "المادة ناقصة"))
        elif hits >= DEFECT_MIN_PASS:
            checks.append((f"دقة {j}", "ثبت"))
        elif hits <= DEFECT_MAX_FAIL:
            checks.append((f"دقة {j}", "لم يثبت"))
        else:
            checks.append((f"دقة {j}", "غير محسوم"))

    for (j, ru), counts in control_summary.items():
        if j in EXPLORATORY or not counts:
            continue
        worst = max(counts["A"], counts["B"])
        total = sum(counts.values())
        checks.append(
            (
                f"إنذار كاذب {j} تشغيل {ru}",
                "ثبت" if worst <= CONTROL_MAX_SIDE else "لم يثبت",
            )
        )

    for j, value in consistency.items():
        if j in EXPLORATORY:
            continue
        checks.append((f"ثبات {j}", "ثبت" if value >= CONSISTENCY_MIN else "لم يثبت"))

    for pair, value in kappas.items():
        if set(pair) & set(EXPLORATORY):
            continue
        if EXTERNAL in judges and EXTERNAL not in pair:
            continue  # اتفاق العائلة الواحدة يُعرض ولا يُحكم به
        checks.append((f"كابا {pair[0]}×{pair[1]}", "ثبت" if value >= KAPPA_MIN else "لم يثبت"))

    states = {state for _, state in checks}
    if not checks or short:
        return "لا يُحكم", checks
    if "لم يثبت" in states:
        return "لم يثبت", checks
    if "غير محسوم" in states:
        return "لا يُحكم", checks
    return "ثبت", checks


def self_test():
    random.seed(7)
    rows = []
    pairs = [f"p{i:02d}" for i in range(1, 21)] + [f"c{i:02d}" for i in range(1, 11)]
    truth = {pid: random.choice(["A", "B"]) if pid.startswith("p") else "none" for pid in pairs}
    for judge in ("sonnet", "opus"):
        for run in (1, 2, 3):
            for pid in pairs:
                is_defect = pid.startswith("p")
                correct = truth[pid]
                if is_defect:
                    v = correct if random.random() < 0.85 else random.choice(["A", "B"])
                else:
                    v = "tie" if random.random() < 0.6 else random.choice(["A", "B"])
                rows.append(
                    {
                        "pair_id": pid,
                        "kind": "defect" if is_defect else "control",
                        "correct": correct,
                        "judge": judge,
                        "run": run,
                        "verdict": v,
                    }
                )
    report, accuracy, control_summary, consistency, kappas = analyze(rows)
    print("\n".join(report))
    state, checks = verdict(accuracy, control_summary, consistency, kappas, ["sonnet", "opus"])
    print("\nالحكم:", state)
    for name, s in checks:
        print(f"  - {name}: {s}")
    assert 0 <= accuracy[("sonnet", 1)][0] <= 20
    assert all(0 <= v <= 1 for v in consistency.values())
    assert all(-1 <= v <= 1 for v in kappas.values())
    _check_rules()
    _check_external()
    print("\nالاختبار الذاتي نجح: الحسابات تعمل.")


def _check_rules():
    """حالات معروفة الجواب من الخطة المسجّلة."""

    def build(n_defect, flip_controls, runs=(1, 2, 3)):
        rows = []
        for run in runs:
            for i in range(n_defect):
                rows.append(
                    dict(pair_id=f"p{i}", kind="defect", correct="A", judge="j", run=run, verdict="A")
                )
            for i in range(10):
                v = "tie"
                if flip_controls and run == 2:
                    v = "A" if i % 2 == 0 else "B"
                rows.append(
                    dict(pair_id=f"c{i}", kind="control", correct="none", judge="j", run=run, verdict=v)
                )
        return rows

    def state(rows):
        _, acc, ctl, con, kap = analyze(rows)
        return verdict(acc, ctl, con, kap, ["j"])[0]

    assert state(build(20, False)) == "ثبت"
    assert state(build(20, True)) == "لم يثبت"  # ثبات 20 من 30
    assert state(build(6, False)) == "لا يُحكم"  # المادة دون 20 زوج عيب
    assert state(build(20, False, runs=(1,))) == "لا يُحكم"  # تشغيل واحد
    assert state(build(20, False, runs=(2, 3))) == "لا يُحكم"  # التشغيل الأول غائب


def _check_external():
    """حَكَم خارجي بتشغيل واحد لا يجعل المادة ناقصة، والاستكشافي لا يغيّر الحكم."""
    rows = []
    for judge, runs, good in (("opus", (1, 2, 3), True), (EXTERNAL, (1,), True), ("chatgpt", (1,), False)):
        for run in runs:
            for i in range(30):
                defect = i < 20
                pos = ("A" if i % 2 else "B") if defect else "tie"
                v = ("A" if good else "B") if defect else "tie"
                rows.append(dict(pair_id=f"x{i}", kind="defect" if defect else "control",
                                 correct="A" if defect else "none", judge=judge, run=run, verdict=v, pos=pos))
    _, acc, ctl, con, kap = analyze(rows)
    state, checks = verdict(acc, ctl, con, kap, sorted({r["judge"] for r in rows}))
    assert state == "ثبت", checks
    assert not any("chatgpt" in name for name, _ in checks)


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--self-test":
        self_test()
        return
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    rows = load(sys.argv[1])
    report, accuracy, control_summary, consistency, kappas = analyze(rows)
    judges = sorted({r["judge"] for r in rows})
    print("\n".join(report))
    state, checks = verdict(accuracy, control_summary, consistency, kappas, judges)
    print("\nالحكم:", state)
    for name, s in checks:
        print(f"  - {name}: {s}")
    print("\nثبّت هذه النتيجة في tests/log.md كما هي، مع حجم العينة.")


if __name__ == "__main__":
    main()
