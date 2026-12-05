import pickle, sys, math, statistics as st
S=sys.argv[1]; res=pickle.load(open(S+'/ict/res.pkl','rb'))
def s(xs,i=2):
    v=[x[i] for x in xs]
    if len(v)<2: return (len(v),0,0)
    m=st.mean(v); se=st.pstdev(v)/math.sqrt(len(v)); return (len(v),m,m/se if se else 0)
rows=[]
for k,xs in res.items():
    a=s([x for x in xs if x[0]<'2026']); b=s([x for x in xs if '2026'<=x[0]<='2026-11-10']); c=s([x for x in xs if x[0]>'2026-11-10'])
    rows.append((k,a,b,c))
print('variants',len(rows))
both=[r for r in rows if r[1][1]>0 and r[2][1]>0]; print('positive pts in BOTH years:',len(both),'(chance ~25% =',round(len(rows)/4),')')
sig=[r for r in rows if r[1][2]>=2 and r[2][2]>=2]; print('t>=2 in both years:',len(sig))
tr=[r for r in rows if r[1][2]>=2 and r[1][0]>=20]; print('train 2025 t>=2 (n>=20):',len(tr))
for r in sorted(tr,key=lambda r:-r[1][2]):
    k,a,b,c=r; print(f"  {k}: 2025 n={a[0]} {a[1]:+.2f}pts t={a[2]:.1f} | 2026 n={b[0]} {b[1]:+.2f} t={b[2]:.1f} | Nov-Dec n={c[0]} {c[1]:+.2f}")
tr2=[r for r in rows if r[2][2]>=2 and r[2][0]>=20]; print('reverse: 2026 t>=2 (n>=20):',len(tr2))
for r in sorted(tr2,key=lambda r:-r[2][2]):
    k,a,b,c=r; print(f"  {k}: 2026 n={b[0]} {b[1]:+.2f} t={b[2]:.1f} | 2025 n={a[0]} {a[1]:+.2f} t={a[2]:.1f} | Nov-Dec n={c[0]} {c[1]:+.2f}")
allp=[x[2] for xs in res.values() for x in xs]; print('all trades pooled avg pts %+.2f'%st.mean(allp))
