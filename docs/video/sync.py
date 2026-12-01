import numpy as np, sqlite3, datetime as dt
FPS=15
DB=r'C:\Users\javie\Desktop\Universidad\Master\master_2627\research_2627\scada-trafico-clasificacion\data\scada.db'
T0=dt.datetime(2026,11,30,23,57,11,tzinfo=dt.timezone.utc)
c=sqlite3.connect(DB)
def ev(pat):
    out=[]
    for ts,e in c.execute("select ts_utc,event from events where session_id=5 and source='ARDUINO' and ts_utc between '2026-11-30T23:57' and '2026-12-01T00:02' order by id"):
        if e.startswith(pat): out.append((dt.datetime.fromisoformat(ts)-T0).total_seconds())
    return np.array(out)
def edges(sig,thr):
    b=sig>thr; d=np.diff(b.astype(int))
    return (np.where(d==1)[0]+1)/FPS, (np.where(d==-1)[0]+1)/FPS
def fit(name, ups, downs, ev_up, ev_down):
    best=None
    for off in np.arange(-5,5,0.01):
        errs=[]
        for e,E in ((ups,ev_up),(downs,ev_down)):
            for t in e:
                d=np.abs(E+off-t).min(); errs.append(d)
        errs=np.array(errs); score=np.sum(np.minimum(errs,0.5))
        if best is None or score<best[0]: best=(score,off,errs)
    s,off,errs=best
    ok=errs<0.5
    print(f'{name}: offset {off:+.2f} s (video_t = db_t - T0 + offset), matched {ok.sum()}/{len(errs)}, median err {np.median(errs[ok]):.3f}')
    # refine: mean residual of matched
    res=[]
    for e,E in ((ups,ev_up),(downs,ev_down)):
        for t in e:
            k=np.abs(E+off-t).argmin()
            if abs(E[k]+off-t)<0.5: res.append(t-E[k])
    print('   residual offsets', np.round(res,2), 'mean', round(float(np.mean(res)),3))
    return float(np.mean(res))
sc=np.load('sc_sig.npy'); up,dn=edges(sc,20)
o_sc=fit('screencast (green lamp)', up, dn, ev('LIGHT G'), ev('LIGHT Y'))
ph=np.load('ph_sig.npy'); up,dn=edges(ph,0.05)   # up = bar back closed, dn = bar leaves (opening)
o_op=fit('phone (barrier)', dn, up, ev('BARRIER OPENING'), ev('BARRIER CLOSED'))
open('offsets.txt','w').write(f'{o_sc} {o_op}\n')
