#!/usr/bin/env python3
"""استكشافي، غير مسجَّل مسبقاً: يجمع تشغيلين لـ PREREG3 على الحزم نفسها (K01..K18)
ويحسب σ المجمَّع (ست أحكام لكل محادثة) وفاصله ونطاقيه.

الاستعمال:  python3 -I pool_runs.py <مجلد_تقارير_التشغيل_الأول> <مجلد_تقارير_التشغيل_الثاني>
يقرأ خريطة التسمية data3/MAPPING3.json، فلا يُشغَّل قبل انتهاء كل تحكيم.
"""
import importlib.util
import json
import math
import pathlib
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("analyze3", ROOT / "analyze3.py")
a3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a3)

# كاي-تربيع، df=30: الكميّان 2.5% و97.5% (جدول قياسي)
CHI_LO, CHI_HI = 16.791, 46.979


def load(directory: pathlib.Path, mapping: dict) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {c: [] for c in "ABCDEF"}
    for label, meta in mapping.items():
        score = a3.read_scores(directory / f"{label}.md")
        if score is None:
            sys.exit(f"تقرير ناقص أو غير مقروء: {directory / (label + '.md')}")
        out[meta["conv"]].append(score)
    return out


def sigma(per: dict[str, list[float]]) -> tuple[float, int]:
    variances = [statistics.variance(v) for v in per.values()]
    dfs = sum(len(v) - 1 for v in per.values())
    return math.sqrt(sum(variances) / len(variances)), dfs


def main() -> int:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    mapping = json.loads((ROOT / "data3/MAPPING3.json").read_text(encoding="utf-8"))["map"]
    first = load(pathlib.Path(sys.argv[1]), mapping)
    second = load(pathlib.Path(sys.argv[2]), mapping)
    for name, per in (("التشغيل الأول", first), ("التشغيل الثاني", second)):
        s, df = sigma(per)
        print(f"{name}: σ = {s:.3f} (df = {df})")
    pooled = {c: first[c] + second[c] for c in "ABCDEF"}
    s, df = sigma(pooled)
    lo, hi = s * math.sqrt(df / CHI_HI), s * math.sqrt(df / CHI_LO)
    k3, k1 = 1.96 * math.sqrt(2 / 3), 1.96 * math.sqrt(2)
    print(f"المجمَّع (ست أحكام لكل محادثة): σ = {s:.3f} (df = {df})، فاصل 95% ≈ [{lo:.3f}، {hi:.3f}]")
    print(f"نطاق مقارنة متوسطَي ثلاثة محكّمين = {k3 * s:.3f} (فاصل [{k3 * lo:.3f}، {k3 * hi:.3f}])")
    print(f"نطاق درجات محكّم واحد (التشغيل الأول القديم) = {k1 * s:.3f} (فاصل [{k1 * lo:.3f}، {k1 * hi:.3f}])")
    print("\nمتوسط كل محادثة، التشغيل الأول مقابل الثاني:")
    for c in "ABCDEF":
        a, b = statistics.fmean(first[c]), statistics.fmean(second[c])
        print(f"  {c}: {a:.3f} مقابل {b:.3f}  (فرق {a - b:+.3f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
