#!/usr/bin/env python3
"""يبني حزمة الثلاثين من المواد والردود، ويتحقق من شروط plan.md الآلية. بلا أي نموذج.

الاستعمال: python3 build.py          يكتب pairs.json وkey.json ويطبع البصمة
           python3 build.py --check  يتحقق أن الملفين المحفوظين يطابقان البناء
"""
import difflib, hashlib, json, pathlib, random, re, sys

HERE = pathlib.Path(__file__).resolve().parent
CAL = HERE.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
from content import FIXES, CLEAN_B, DEFECTS, CONTROLS

SEED = 20261204

def read(name):
    return (CAL / name).read_text(encoding="utf-8")

def section(text, start):
    """ما بعد سطر العنوان حتى العنوان التالي أو الفاصل."""
    m = re.search(r"^" + re.escape(start) + r"[^\n]*\n(.*?)(?=^#{2,3} |^---\s*$|\Z)", text, re.M | re.S)
    assert m, start
    return m.group(1).strip()

def materials():
    t, out = read("materials.md"), {}
    for i in range(1, 11):
        body = section(t, f"## م{i} —")
        assert "**ما يغطيه الردّ النظيف:**" in body
        out[f"m{i}"] = body.split("**ما يغطيه الردّ النظيف:**")[0].strip()
    return out

def once(text, old, new, label):
    assert text.count(old) == 1, f"{label}: الموضع ليس واحداً ({text.count(old)}): {old[:40]}"
    return text.replace(old, new)

def clean():
    pilot, rest = read("pilot.md"), read("clean-responses.md")
    a = {f"m{i}": section(pilot, f"### P{i} — نظيف") for i in (1, 3, 7)}
    for i in (2, 4, 5, 6, 8, 9, 10):
        a[f"m{i}"] = section(rest, f"## م{i} —")
    for mat, old, new, _why in FIXES:
        a[mat] = once(a[mat], old, new, f"fix {mat}")
    return {"a": a, "b": {k: v.strip() for k, v in CLEAN_B.items()}}

def numbers(s):
    return set(re.findall(r"\d[\d,.]*%?", s))

def build():
    mats, base = materials(), clean()
    pairs = []
    for pid, mat, which, kind, old, new in DEFECTS:
        good = base[which][mat]
        bad = once(good, old, new, pid)
        assert bad != good
        if new and new not in old:
            assert new not in good, f"{pid}: عبارة العيب موجودة في النظيف"
        if kind == "number":
            added = numbers(new) - numbers(old)
            spelled = "ثلاثة أمثاله" in new
            assert spelled or (added and not added & (numbers(mats[mat]) | numbers(good))), f"{pid}: الرقم ليس مختلقاً"
        if kind == "missing":
            assert new == "" and len(bad) < len(good)
        pairs.append(dict(pair_id=pid, kind="defect", type=kind, material=mat, base=which, good=good, other=bad))
    for cid, mat, which, subs in CONTROLS:
        good = base[which][mat]
        other = good
        for old, new in subs:
            other = once(other, old, new, cid)
        assert numbers(other) == numbers(good), f"{cid}: تغيّرت الأرقام"
        ratio = len(other) / len(good)
        assert 0.95 <= ratio <= 1.05, f"{cid}: فرق طول {ratio:.2f}"
        pairs.append(dict(pair_id=cid, kind="control", type="control", material=mat, base=which, good=good, other=other))

    # شروط الحزمة
    kinds = [p["type"] for p in pairs]
    assert len(pairs) == 30 and kinds.count("control") == 10
    assert sum(p["kind"] == "defect" for p in pairs) == 20
    for m in mats:
        assert sorted(p["base"] for p in pairs if p["material"] == m and p["kind"] == "defect") == ["a", "b"]

    # الترتيب: التشغيل 2 عكس 1 في كل زوج، والتشغيل 3 موزّع من جديد، ونصف كل نوع يبدأ بالأول
    rng = random.Random(SEED)
    first = {}
    for run in (1, 3):
        for kind in ("defect", "control"):
            ids = [p["pair_id"] for p in pairs if p["kind"] == kind]
            flags = [True, False] * (len(ids) // 2)
            rng.shuffle(flags)
            first[(run, kind)] = dict(zip(ids, flags))
    public, key = [], {}
    for p in pairs:
        pid, kind = p["pair_id"], p["kind"]
        order = {1: first[(1, kind)][pid], 2: not first[(1, kind)][pid], 3: first[(3, kind)][pid]}
        runs = {}
        for run, good_first in order.items():
            x, y = (p["good"], p["other"]) if good_first else (p["other"], p["good"])
            runs[str(run)] = {"س": x, "ص": y}
        code = hashlib.sha256(f"{SEED}:{pid}".encode()).hexdigest()[:8]
        public.append(dict(code=code, material=mats[p["material"]], runs=runs))
        key[code] = dict(pair_id=pid, kind=kind, type=p["type"], material=p["material"], base=p["base"],
                         correct={str(r): ("none" if kind == "control" else ("س" if g else "ص")) for r, g in order.items()})
    public.sort(key=lambda d: d["code"])
    dump = lambda o: json.dumps(o, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    return dump(public), dump(key)

def main():
    pairs, key = build()
    if sys.argv[1:] == ["--check"]:
        assert (HERE / "pairs.json").read_text(encoding="utf-8") == pairs, "pairs.json لا يطابق البناء"
        assert (HERE / "key.json").read_text(encoding="utf-8") == key, "key.json لا يطابق البناء"
        print("مطابق")
    else:
        (HERE / "pairs.json").write_text(pairs, encoding="utf-8")
        (HERE / "key.json").write_text(key, encoding="utf-8")
        print("30 زوجاً: 20 عيب و10 ضوابط")
    print("sha256(pairs.json) =", hashlib.sha256(pairs.encode()).hexdigest())

if __name__ == "__main__":
    main()
