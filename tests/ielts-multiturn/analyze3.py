#!/usr/bin/env python3
"""يحسب σ ونطاق التكافؤ من تقارير التحكيم في data3/judges/، ويعيد قراءة التشغيل الأول.

لا يقرأ أي شيء غير: تقارير المحكّمين، وخريطة التسمية، ونتائج التشغيل الأول.
"""
import json
import math
import pathlib
import re
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parent
CRIT = re.compile(r"^C([1-5])\s*[:：]\s*([0-9]+(?:[.٫][0-9]+)?)", re.M)


def read_scores(path: pathlib.Path) -> float | None:
    found = CRIT.findall(path.read_text(encoding="utf-8"))
    if len(found) != 5:
        return None
    values = [float(v.replace("٫", ".")) for _, v in found]
    if any(v < 1 or v > 5 for v in values):
        return None
    return sum(values) / 5


def coach_chars(text: str) -> int:
    total, inside = 0, False
    for line in text.splitlines():
        if line.startswith("### "):
            inside = "المدرّب" in line
            continue
        if inside:
            total += len(line)
    return total


def spearman(xs: list[float], ys: list[float]) -> float:
    def ranks(vs: list[float]) -> list[float]:
        order = sorted(range(len(vs)), key=lambda i: vs[i])
        out = [0.0] * len(vs)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vs[order[j + 1]] == vs[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                out[order[k]] = avg
            i = j + 1
        return out

    rx, ry = ranks(xs), ranks(ys)
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else float("nan")


def main() -> int:
    mapping = json.loads((ROOT / "data3/MAPPING3.json").read_text(encoding="utf-8"))["map"]
    judges = ROOT / "data3/judges"

    per_conv: dict[str, list[float]] = {c: [] for c in "ABCDEF"}
    missing = []
    for label, meta in mapping.items():
        path = judges / f"{label}.md"
        if not path.exists():
            missing.append(label)
            continue
        score = read_scores(path)
        if score is None:
            missing.append(f"{label} (صيغة غير مقروءة)")
            continue
        per_conv[meta["conv"]].append(score)

    if missing:
        print(f"ناقص أو غير مقروء: {len(missing)} ← {', '.join(missing)}")
        if len(missing) > 0:
            print("لا تُحسب σ على مادة ناقصة. أكمل التحكيم ثم أعد.")
            return 1

    print("## الدرجات\n")
    print("| المحادثة | المحكّمون | المتوسط | SD |")
    print("|---|---|---|---|")
    variances, dfs = [], 0
    conv_mean = {}
    for conv, scores in per_conv.items():
        sd = statistics.stdev(scores)
        conv_mean[conv] = statistics.fmean(scores)
        variances.append(sd**2)
        dfs += len(scores) - 1
        print(f"| {conv} | {' / '.join(f'{s:.2f}' for s in scores)} | {conv_mean[conv]:.3f} | {sd:.3f} |")

    sigma = math.sqrt(sum(variances) / len(variances))
    band = 1.96 * sigma * math.sqrt(2 / 3)
    rel = 1 / math.sqrt(2 * dfs)

    print(f"\n**σ** = {sigma:.3f}  (خطأ نسبي ≈ {rel * 100:.0f}%، df = {dfs})")
    print(f"**نطاق التكافؤ** = 1.96 × σ × √(2/3) = **{band:.3f}**")

    if 0.55 <= band <= 0.65:
        print("\n**تنبيه:** النطاق داخل 0.55–0.65 ← يُفتح التوسّع المشروط (البند 8) بثلاثة محكّمين إضافيين.")
    else:
        print("\nالنطاق خارج 0.55–0.65 ← لا توسّع.")

    run1 = json.loads((ROOT / "data/scores.json").read_text(encoding="utf-8"))
    inv = run1["inv"]
    old = {p: statistics.fmean(run1["scores"][lab]) for lab, p in inv.items()}
    # درجات التشغيل الأول من محكّم واحد لكل محادثة، فنطاقها 1.96σ√2 لا نطاق متوسطَي ثلاثة محكّمين
    band1 = 1.96 * sigma * math.sqrt(2)
    print("\n## إعادة قراءة التشغيل الأول (درجة محكّم واحد)\n")
    print(f"النطاق المستعمل = 1.96 × σ × √2 = **{band1:.3f}**\n")
    print("| الزوج | الفرق | النطاق | الحكم |")
    print("|---|---|---|---|")
    prompts = sorted(old)
    for i, a in enumerate(prompts):
        for b in prompts[i + 1:]:
            diff = abs(old[a] - old[b])
            verdict = "فرق" if diff >= band1 else "تعادل"
            print(f"| {a} − {b} | {diff:.2f} | {band1:.2f} | {verdict} |")

    lengths = {c: coach_chars((ROOT / f"data/conv_{c}.txt").read_text(encoding="utf-8")) for c in "ABCDEF"}
    rho = spearman([lengths[c] for c in "ABCDEF"], [conv_mean[c] for c in "ABCDEF"])
    print(f"\n**انحياز الطول** (سبيرمان، n=6): ρ = {rho:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
