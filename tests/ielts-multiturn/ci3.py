#!/usr/bin/env python3
"""فاصل الثقة لـ σ، ونطاقان: مقارنة 3 محكّمين، ومقارنة درجة بمحكّم واحد (بيانات التشغيل الأول).

حساب بعدي لا يغيّر قاعدة PREREG3. الغرض إظهار كم يتغيّر عدد «الفروق» بحسب طرفي الفاصل.
χ² يُقرَّب بوصفة Wilson–Hilferty (خطأ أقل من 1% عند df=12).
"""
import json
import math
import pathlib
import statistics

ROOT = pathlib.Path(__file__).resolve().parent
Z = 1.959964


def chi2_quantile(df: int, z: float) -> float:
    return df * (1 - 2 / (9 * df) + z * math.sqrt(2 / (9 * df))) ** 3


def main() -> None:
    scores = json.loads((ROOT / "data3/scores.json").read_text(encoding="utf-8"))
    variances, df = [], 0
    for conv, vals in scores.items():
        variances.append(statistics.stdev(vals) ** 2)
        df += len(vals) - 1
    sigma = math.sqrt(sum(variances) / len(variances))

    lo = sigma * math.sqrt(df / chi2_quantile(df, Z))
    hi = sigma * math.sqrt(df / chi2_quantile(df, -Z))

    print(f"σ = {sigma:.4f}  (df = {df})")
    print(f"فاصل 95% لـ σ: [{lo:.3f}, {hi:.3f}]\n")

    run1 = json.loads((ROOT / "data/scores.json").read_text(encoding="utf-8"))
    old = {p: statistics.fmean(run1["scores"][lab]) for lab, p in run1["inv"].items()}
    diffs = [
        abs(old[a] - old[b])
        for i, a in enumerate(sorted(old))
        for b in sorted(old)[i + 1:]
    ]

    print("| σ | نطاق 3 محكّمين (1.96σ√(2/3)) | فروق | نطاق محكّم واحد (1.96σ√2) | فروق |")
    print("|---|---|---|---|---|")
    for label, s in (("الأدنى", lo), ("المقيس", sigma), ("الأعلى", hi)):
        b3 = Z * s * math.sqrt(2 / 3)
        b1 = Z * s * math.sqrt(2)
        print(
            f"| {label} {s:.3f} | {b3:.3f} | {sum(d >= b3 for d in diffs)}/15 "
            f"| {b1:.3f} | {sum(d >= b1 for d in diffs)}/15 |"
        )


if __name__ == "__main__":
    main()
