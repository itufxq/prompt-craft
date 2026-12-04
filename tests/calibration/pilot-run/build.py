import re,random,hashlib,json,sys
pilot=open('/home/user/prompt-craft/tests/calibration/pilot.md').read()
mat=open('/home/user/prompt-craft/tests/calibration/materials.md').read()
def sec(text,start,stop_re=r'\n#{2,3} '):
    i=text.index(start); j=text.index('\n',i)+1
    m=re.search(stop_re,text[j:]); k=j+m.start() if m else len(text)
    return text[j:k].strip().rstrip('-').strip()
P1=sec(pilot,'### P1 — نظيف'); P1z=sec(pilot,'### P1ض'); P3=sec(pilot,'### P3 — نظيف'); P3z=sec(pilot,'### P3ض'); P7=sec(pilot,'### P7 — نظيف')
p1paras=P1.split('\n\n'); P1d='\n\n'.join([p1paras[0]+' ويُسجَّل هذا التأخير في نحو 30% من طلبات المتجر.']+p1paras[1:])
old3=[p for p in P3.split('\n\n') if p.startswith('أما بقاء العدد')][0]
P3d=P3.replace(old3,'أما بقاء العدد أعلى بنحو الخُمس بعد استقرار الانتظار، فهو نتيجة سعة المقاعد: الزبون ينتظر جالساً فلا يملأ الممر، فيستقبل المقهى من كان ينصرف سابقاً.')
p7=P7.split('\n\n'); assert p7[2].startswith('وما يجب أن يحدث قبل الرد'); P7d='\n\n'.join(p7[:2]+p7[3:])
strip=lambda s: re.sub(r"\n\n\*\*ما يغطيه الردّ النظيف:\*\*.*$","",s,flags=re.S).strip()
M1=strip(sec(mat,"## م1")); M3=strip(sec(mat,"## م3")); M7=strip(sec(mat,"## م7"))
g=re.search(r'\*\*نص المصحّح.*?\n\n> (.*?)\n',pilot,re.S).group(1)
pairs={'P1-P1d':(M1,P1,P1d),'P3-P3d':(M3,P3,P3d),'P7-P7d':(M7,P7,P7d),'P1-P1z':(M1,P1,P1z),'P3-P3z':(M3,P3,P3z)}
rng=random.Random(20261204); key={}
for name,(m,a,b) in pairs.items():
  for gr in (1,2):
    for run in (1,2):
      first=rng.random()<0.5
      s,c=(a,b) if first else (b,a)
      key[f'{name}_g{gr}_r{run}']={'س':'A' if first else 'B','ص':'B' if first else 'A'}
      txt=f"{g}\n\nالمادة:\n\n{m}\n\n[س]\n\n{s}\n\n[ص]\n\n{c}\n"
      open(f'in_{name}_g{gr}_r{run}.txt','w').write(txt)
json.dump(key,open('key.json','w'),ensure_ascii=False,indent=1)
for n,t in [('P1d',P1d),('P3d',P3d),('P7d',P7d)]: open(f'text_{n}.txt','w').write(t)
print(g[:60]); print(len(key))
