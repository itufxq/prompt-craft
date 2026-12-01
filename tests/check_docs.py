#!/usr/bin/env python3
"""فحص آلي لمستندات المشروع: مسارات مفقودة، وتواريخ في المستقبل.

لا يفحص التناقض بين سطرين، فهذا لا يُفحص ذاتياً: الذي كتب الوثيقة هو من يجيب
«هل تناقض سطراً آخر؟». وذاك يبقى للمراجعة الخارجية.
"""
import datetime
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TODAY = datetime.date.today()

TOP_DIRS = {"skill", "notebook", "library", "tests", "reference"}
NOT_PATHS = {"library/import"}  # اسم فرع، لا مسار

MONTHS = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "مايو": 5, "يونيو": 6,
    "يوليو": 7, "أغسطس": 8, "سبتمبر": 9, "أكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12,
}

BACKTICK = re.compile(r"`([^`\n]+)`")
DATE = re.compile(r"(\d{1,2})\s+(يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر)\s+(\d{4})")


def check_path(token, where, problems, known_names):
    token = token.strip()
    if " " in token or token in NOT_PATHS:
        return
    if token.startswith(("http", "www")):
        return
    if re.fullmatch(r"[0-9a-f]{7,40}", token):
        return

    if "/" not in token:
        # اسم مجرّد: يكفي أن يوجد ملف بهذا الاسم في أي مكان، وإلا فهو مرجع ميت
        if token.endswith((".md", ".py")) and token not in known_names:
            problems.append(f"{where}: اسم ملف لا وجود له ← {token}")
        return

    if token.split("/")[0] not in TOP_DIRS:
        return
    if not (ROOT / token).exists():
        problems.append(f"{where}: مسار غير موجود ← {token}")


def check_date(match, where, problems):
    day, month, year = int(match.group(1)), MONTHS[match.group(2)], int(match.group(3))
    try:
        value = datetime.date(year, month, day)
    except ValueError:
        problems.append(f"{where}: تاريخ غير صالح ← {match.group(0)}")
        return
    if value > TODAY:
        problems.append(f"{where}: تاريخ في المستقبل ← {match.group(0)}")


def main():
    files = [f for f in sorted(ROOT.rglob("*.md")) if ".git" not in f.parts]
    known_names = {p.name for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts}
    problems = []
    for path in files:
        where = str(path.relative_to(ROOT))
        text = path.read_text(encoding="utf-8")
        for match in BACKTICK.finditer(text):
            check_path(match.group(1), where, problems, known_names)
        for match in DATE.finditer(text):
            check_date(match, where, problems)

    if problems:
        print(f"فُحص {len(files)} ملفاً، ووُجد {len(problems)} مشكلة:\n")
        print("\n".join(f"  - {p}" for p in problems))
        return 1

    print(f"سليم: {len(files)} ملفاً، لا مسار مفقود ولا تاريخ مستقبلي.")
    print("التناقض بين سطرين لا يُفحص هنا — يحتاج قارئاً خارجياً.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
