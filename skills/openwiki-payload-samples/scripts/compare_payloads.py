import json,glob,re,sys
root=sys.argv[1]
items=[]
for f in sorted(glob.glob(root+'/*/payloads/payloads.json')):
  repo=f.split('/')[-3]
  for it in json.load(open(f))['items']: it['repo']=repo; items.append(it)
def leaves(p):
  if not p or not p.get('fields'): return set()
  out=set()
  for x in p['fields']:
    seg=[s for s in re.split(r'[.\[\]]+',x['path']) if s and s not in ('_embedded','_links','href')]
    if seg: out.add(seg[-1].lower())
  return out
def jac(a,b): return len(a&b)/len(b) if a and b else None
callers=[i for i in items if i['kind']=='calls' or (i['kind']=='messaging' and i.get('direction')=='publishes')]
callees=[i for i in items if i['kind']=='serves' or (i['kind']=='messaging' and i.get('direction')=='consumes')]
for c in callers:
  if c['kind']=='messaging':
    cs=leaves(c.get('message')); pairs=[('message','message')]
  else:
    pairs=[('sends','accepts'),('expects','returns')]
  scored=[]
  for e in callees:
    if e['repo']==c['repo']: continue
    if (c['kind']=='messaging')!=(e['kind']=='messaging'): continue
    if c.get('method') and e.get('method') and c['method']!=e['method']: continue
    tot=[];detail=[]
    for a,b in pairs:
      A,B=leaves(c.get(a)),leaves(e.get(b))
      if a in('expects',): A,B=B,A
      j=jac(A,B)
      if j is not None: tot.append(j); detail.append(f"{a}/{b} {len(A&B)}/{len(B)}")
    if tot: scored.append((sum(tot)/len(tot),e,detail))
  scored.sort(key=lambda x:-x[0])
  if not scored: continue
  tgt=c.get('target') or c.get('destination')
  print(f"\n{c['repo']} {c.get('method','')} {tgt} {c.get('path','')}")
  for s,e,d in scored[:3]:
    print(f"   {s:.2f}  {e['repo']} {e.get('method','')} {e.get('path') or e.get('destination')}  [{'; '.join(d)}]")
