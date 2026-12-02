#!/usr/bin/env python3
"""يبني حزم التحكيم الثمانية عشر لـ PREREG3: حزمة لكل تحكيم، محادثة واحدة، بلا اسم.

يُشغَّل مرة واحدة قبل أول تحكيم. البذرة مثبتة، فالمخرجات قابلة لإعادة الإنتاج.
"""
import hashlib
import json
import pathlib
import random

ROOT = pathlib.Path(__file__).resolve().parent
SEED = 20261202
CONVS = ["A", "B", "C", "D", "E", "F"]
REPS = [1, 2, 3]


def main() -> None:
    role = (ROOT / "frozen/judge-role.md").read_text(encoding="utf-8")
    card = (ROOT / "frozen/student-card.md").read_text(encoding="utf-8").strip()

    pairs = [(c, r) for c in CONVS for r in REPS]
    labels = [f"K{i:02d}" for i in range(1, len(pairs) + 1)]
    rng = random.Random(SEED)
    rng.shuffle(labels)
    assignment = dict(zip(pairs, labels))

    out = ROOT / "data3/packets"
    out.mkdir(parents=True, exist_ok=True)

    for (conv, rep), label in assignment.items():
        conv_text = (ROOT / f"data/conv_{conv}.txt").read_text(encoding="utf-8").strip()
        auto_text = (ROOT / f"data/auto_{conv}.txt").read_text(encoding="utf-8").strip()
        text = role.replace("{CARD}", card).replace("{AUTOCHECK}", auto_text)
        packet = f"{text.rstrip()}\n\n===== المحادثة =====\n\n{conv_text}\n"
        (out / f"{label}.txt").write_text(packet, encoding="utf-8")

    mapping = {
        "seed": SEED,
        "note": "conv+rep ← label. الملف مدفوع للسلامة من الضياع، والعمى إجرائي: المحكّم يتلقّى حزمة واحدة ولا يرى المستودع.",
        "map": {label: {"conv": c, "rep": r} for (c, r), label in assignment.items()},
        "reverse": {f"{c}{r}": label for (c, r), label in assignment.items()},
    }
    (ROOT / "data3/MAPPING3.json").write_text(
        json.dumps(mapping, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    digest = hashlib.sha256((ROOT / "data3/MAPPING3.json").read_bytes()).hexdigest()[:12]
    print(f"حزم: {len(assignment)}  |  بصمة MAPPING3: {digest}")


if __name__ == "__main__":
    main()
