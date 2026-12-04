import runpy, sys, math, statistics as st
sys.argv=['x',sys.argv[1]]
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()): g=runpy.run_path(sys.argv[1]+'/fade_gex.py')
rows=g['rows']; tier=g['tier']
for i in range(1,len(rows)): rows[i]['pc']=rows[i-1]['c'] if rows[i-1]['d']<rows[i]['d'] else None
for E in (575,580,600):
  for th in (0.3,0.6):
    out=[]
    for y in ('2025','2026'):
      v=[]
      for r in rows:
        if not r['d'].startswith(y) or E not in r['m'] or not r.get('pc'): continue
        p=r['m'][E][0]; gap=(p-r['pc'])/r['mu']
        if abs(gap)<th: continue
        v.append(math.copysign(1,gap)*(r['c']-p))
      m=st.mean(v); se=st.pstdev(v)/math.sqrt(len(v)); out.append(f'{y} n={len(v):3d} {m:+5.1f}pts[{m-1.96*se:+5.1f},{m+1.96*se:+5.1f}] w{100*sum(x>0 for x in v)/len(v):.0f}%')
    print(f'entry {E//60}:{E%60:02d} |gap|>={th}m follow gap: ',' | '.join(out))
