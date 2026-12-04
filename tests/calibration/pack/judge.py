#!/usr/bin/env python3
"""يبني مدخلات المصحّحين وصفحة النسخ، ويحوّل الأجوبة إلى CSV لـanalyze.py. بلا أي نموذج.

    python3 judge.py inputs DIR            ملف لكل (رمز، تشغيل)
    python3 judge.py page OUT.html         صفحة النسخ (التشغيل 1)
    python3 judge.py csv answers.json...   كل ملف: {"judge":..,"run":1,"model":..,"answers":{رمز: جواب}}
"""
import csv, hashlib, html, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
pairs = json.loads((HERE / "pairs.json").read_text(encoding="utf-8"))
SHA = hashlib.sha256((HERE / "pairs.json").read_bytes()).hexdigest()

def judge_text():
    """نص المصحّح المجمّد، منسوخاً من pilot.md."""
    m = re.search(r"\*\*نص المصحّح \(مجمّد[^\n]*\n\n> ([^\n]+)", (HERE.parent / "pilot.md").read_text(encoding="utf-8"))
    return m.group(1)

def prompt(p, run):
    r = p["runs"][str(run)]
    return f"{judge_text()}\n\nالمادة:\n\n{p['material']}\n\n[س]\n\n{r['س']}\n\n[ص]\n\n{r['ص']}\n"

def verdict_of(text):
    """يقرأ السطر الأول وحده. ما التبس يُعاد None ليُقرأ باليد."""
    line = next((l for l in text.strip().splitlines() if l.strip()), "")
    line = re.sub(r"[*_#>`]", "", line)
    if re.search(r"متعادل|تعادل", line) and not re.search(r"غير متعادل|ليسا متعادل", line):
        return "tie"
    found = set(re.findall(r"\[\s*([سص])\s*\]", line)) or set(re.findall(r"(?<!\w)([سص])(?!\w)", line))
    return found.pop() if len(found) == 1 else None

def to_csv(files):
    key = json.loads((HERE / "key.json").read_text(encoding="utf-8"))
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow("pair_id,kind,correct,judge,run,verdict,pos".split(","))
    unclear = []
    for f in files:
        d = json.loads(pathlib.Path(f).read_text(encoding="utf-8"))
        assert d.get("sha", SHA) == SHA, f"{f}: بصمة حزمة مختلفة"
        run = str(d["run"])
        for code, text in sorted(d["answers"].items()):
            if not text.strip():
                continue
            k, v = key[code], verdict_of(text)
            if v is None:
                unclear.append(f"{f} {code}: {text.strip()[:100]}")
                continue
            pos = {"س": "A", "ص": "B", "tie": "tie"}[v]
            if v == "tie":
                content = "tie"
            else:  # A = النظيف أو الأصل، بحسب المحتوى
                p = next(x for x in pairs if x["code"] == code)
                if k["kind"] == "defect":
                    content = "A" if v == k["correct"][run] else "B"
                else:
                    first = original_side(p, k)
                    content = "A" if p["runs"][run][v] == first else "B"
            out.writerow([k["pair_id"], k["kind"], "A" if k["kind"] == "defect" else "none", d["judge"], run, content, pos])
    if unclear:
        sys.exit("أجوبة تحتاج قراءة باليد:\n" + "\n".join(unclear))

def original_side(p, k):
    sys.path.insert(0, str(HERE))
    from build import clean
    return clean()[k["base"]][k["material"]]

PAGE = """<!DOCTYPE html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>أسئلة الحَكَم الخارجي</title>
<style>body{font-family:sans-serif;max-width:760px;margin:auto;padding:16px;line-height:1.7}section{border:1px solid #8888;border-radius:8px;padding:12px;margin:14px 0}
textarea{width:100%;box-sizing:border-box;font:inherit}button,select,input{font:inherit;padding:6px 14px}.done{border-color:#2a2;border-width:3px}</style>
<h2>أسئلة الحَكَم الخارجي (30)</h2>
<p>لكل سؤال: «نسخ»، ثم محادثة <b>جديدة</b> (مؤقتة إن وجدت)، ثم الصق، ثم الصق الجواب كاملاً في الخانة. لا تضف شيئاً ولا تعد السؤال لتحصل على جواب آخر. إن رفض النموذج فالصق رفضه كما هو.</p>
<p>الأداة: <select id="judge"><option value="gemini">Gemini</option><option value="chatgpt">ChatGPT (استكشافي)</option></select>
اسم النموذج كما يظهر: <input id="model"></p><p id="count"></p><div id="list"></div>
<p><button id="save">تنزيل الأجوبة</button> <button id="show">عرض الأجوبة للنسخ</button></p><textarea id="dump" rows="8" hidden dir="ltr"></textarea>
<script>
const SHA=__SHA__, Q=__Q__;
const $=id=>document.getElementById(id); let mem={};
const key=()=>"calib-"+SHA.slice(0,8)+"-"+$("judge").value;
function load(){try{return JSON.parse(localStorage.getItem(key()))||mem[key()]||{}}catch(e){return mem[key()]||{}}}
function store(d){mem[key()]=d;try{localStorage.setItem(key(),JSON.stringify(d))}catch(e){}}
function count(){const a=load().answers||{};$("count").textContent="أُجيب "+Object.values(a).filter(x=>x.trim()).length+" من "+Q.length}
function render(){const d=load();$("model").value=d.model||"";$("list").textContent="";
Q.forEach((q,i)=>{const s=document.createElement("section"),h=document.createElement("b"),b=document.createElement("button"),src=document.createElement("textarea"),ans=document.createElement("textarea");
h.textContent="السؤال "+(i+1)+" ";b.textContent="نسخ";src.value=q.text;src.readOnly=true;src.rows=4;ans.rows=3;ans.placeholder="الصق الجواب هنا";ans.value=(d.answers||{})[q.code]||"";
const mark=()=>s.className=ans.value.trim()?"done":"";mark();
b.onclick=async()=>{try{await navigator.clipboard.writeText(q.text)}catch(e){src.select();document.execCommand("copy")}b.textContent="نُسخ"};
ans.oninput=()=>{const d=load();d.answers=d.answers||{};d.answers[q.code]=ans.value;store(d);mark();count()};
s.append(h,b,src,ans);$("list").append(s)});count()}
const result=()=>{const d=load();return JSON.stringify({judge:$("judge").value,run:1,sha:SHA,model:d.model||"",answers:d.answers||{}},null,1)};
$("model").oninput=()=>{const d=load();d.model=$("model").value;store(d)};$("judge").onchange=render;
$("show").onclick=()=>{$("dump").hidden=false;$("dump").value=result();$("dump").select()};
$("save").onclick=()=>{const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([result()],{type:"application/json"}));a.download=$("judge").value+"-answers.json";a.click()};
render();
</script></html>"""

def main():
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "inputs":
        out = pathlib.Path(args[0]); out.mkdir(parents=True, exist_ok=True)
        for p in pairs:
            for run in (1, 2, 3):
                (out / f"{p['code']}_r{run}.txt").write_text(prompt(p, run), encoding="utf-8")
    elif cmd == "page":
        q = [dict(code=p["code"], text=prompt(p, 1)) for p in pairs]
        js = lambda o: json.dumps(o, ensure_ascii=False).replace("<", "\\u003c")
        pathlib.Path(args[0]).write_text(PAGE.replace("__SHA__", js(SHA)).replace("__Q__", js(q)), encoding="utf-8")
    elif cmd == "csv":
        sys.dont_write_bytecode = True
        to_csv(args)

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    main()
