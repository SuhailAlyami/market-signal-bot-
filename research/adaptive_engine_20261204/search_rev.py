"""Search condition combos (decision time x up to 2 features) x action on TRAIN (2025) only; keep combos with
train t >= TMIN and n >= NMIN; evaluate untouched TEST (2026-01..11-10). Bins: train terciles for numeric features."""
import pickle, sys, math, itertools, statistics as st, random
S=sys.argv[1]; TMIN=float(sys.argv[2]); NMIN=int(sys.argv[3])
rows=pickle.load(open(S+'/engine/rows.pkl','rb'))
te=[r for r in rows if r['d']<'2026']; tr=[r for r in rows if r['d']>='2026']
NUM=['v1d','gap','mv','last30','rvq','rng','posr']; CAT=['gex','news','pdl','orng','dow','mon']
cuts={}
for k in NUM:
    for T in (630,690,750,810,870):
        xs=sorted(r['f'][k] for r in tr if r['T']==T); cuts[(k,T)]=(xs[len(xs)//3],xs[2*len(xs)//3])
def binf(r,k):
    if k in CAT: return str(r['f'][k])
    a,b=cuts[(k,r['T'])]; x=r['f'][k]; return 'lo' if x<a else 'mid' if x<b else 'hi'
for r in rows: r['b']={k:binf(r,k) for k in NUM+CAT}
ACT=sys.argv[4].split(',')
def stat(xs):
    if len(xs)<2: return 0,0,0
    m=st.mean(xs); se=st.pstdev(xs)/math.sqrt(len(xs)); return m,(m/se if se>0 else 0),len(xs)
def key_of(r,feats): return (r['T'],)+tuple(r['b'][k] for k in feats)
FE=NUM+CAT; tests=0; cands=[]
for nf in (1,2):
    for feats in itertools.combinations(FE,nf):
        grp={}
        for r in tr: grp.setdefault(key_of(r,feats),[]).append(r)
        for kk,rs in grp.items():
            for a in ACT:
                xs=[r['o'][a] for r in rs if a in r['o']]
                tests+=1
                m,t,n=stat(xs)
                if n>=NMIN and t>=TMIN: cands.append((t,feats,kk,a,m,n))
print('tests',tests,'train candidates t>=',TMIN,':',len(cands))
surv=0
for t,feats,kk,a,m,n in sorted(cands,reverse=True):
    xs=[r['o'][a] for r in te if a in r['o'] and key_of(r,feats)==kk]
    m2,t2,n2=stat(xs); ok=n2>=8 and t2>=2.0
    surv+=ok
    if True: print(f"{'PASS' if ok else '    '} T={kk[0]//60}:{kk[0]%60:02d} {dict(zip(feats,kk[1:]))} {a}: train n={n} {m:+.2f} t={t:.1f} | test n={n2} {m2:+.2f} t={t2:.1f}")
print('survivors (test t>=2, n>=8):',surv,'of',len(cands))
