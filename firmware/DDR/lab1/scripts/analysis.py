import json, math
import numpy as np
# (d, lossA, lossB, rssiA, rssiB, lqA, lqB, rttA(avg,max), rttB(avg,max), lineA, lineB)
TX0_S2 = [  # dia 2, patio, ch25, TX 0 dBm, serie 2 (oficial)
 (1, 0,0, None,None, None,None, (14.0,15),(14.03,19)),
 (10,3,7, -80,-80, 2,2, (14.94,81),(15.88,87)),
 (15,2,1, -68,-70, 3,3, (13.97,14),(14.82,75)),
 (20,2,0, -68,-70, 3,3, (15.19,118),(16.22,117)),
 (25,2,7, -78,-82, 2,2, (14.73,30),(15.95,61)),
 (30,0,1, -79,-83, 3,2, (14.14,19),(15.86,106)),
 (40,1,1, -74,None, 3,None, (14.23,20),(14.86,29)),
 (50,92,43, -80,-83, 2,2, (18.25,37),(19.16,138)),
]
TX0_S1 = [  # dia 2, patio, ch25, TX 0 dBm, serie 1
 (1, 1,0, -57,-56, 3,3, (14.14,19),(14.2,19)),
 (2, 1,0, -67,-69, 3,3, (14.18,19),(14.33,19)),
 (5, 0,3, -74,-79, 3,2, (14.3,19),(14.84,47)),
 (10,73,20, -85,-89, 2,2, (15.30,35),(19.43,139)),
]
TX20 = [
 (1,0,0,-34,-30,3,3,(14.01,15),(13.99,14)),
 (2,0,0,-46,-40,3,3,(14.0,15),(13.99,15)),
 (5,1,0,-42,-37,3,3,(13.98,14),(13.99,14)),
 (10,0,0,-51,-46,3,3,(13.99,15),(14.0,15)),
 (20,0,0,-57,-51,3,3,(13.99,15),(13.99,14)),
 (30,0,0,-69,-68,3,3,(13.99,15),(14.09,25)),
 (40,0,0,-62,-58,3,3,(14.25,37),(13.99,15)),
 (50,1,0,-64,-63,3,3,(14.04,19),(13.98,14)),
 (60,2,1,-72,-71,3,3,(15.71,126),(14.10,19)),
 (80,1,2,-71,-69,3,3,(14.88,50),(15.13,113)),
]
CORR = [ (1,0,-52,3),(2,1,-62,3),(5,0,-62,3),(10,1,-70,3),(20,1,-82,2) ]  # dia 1, pasillo, ch20, TX0, solo A
def pts(rows):
    out=[]
    for r in rows:
        for rs in (r[3], r[4]):
            if rs is not None: out.append((r[0], rs))
    return out
def fit(p):
    x=np.log10([d for d,_ in p]); y=np.array([r for _,r in p],float)
    b,a=np.polyfit(x,y,1); yhat=a+b*x; sd=float(np.std(y-yhat,ddof=2))
    return a,b,sd
res={}
for name,rows in (('TX0',TX0_S1+TX0_S2),('TX20',TX20)):
    a,b,sd=fit(pts(rows)); n=-b/10
    res[name]=dict(P1=round(a,1),slope=round(b,1),n=round(n,2),per_doubling=round(-b*math.log10(2),1),sigma=round(sd,1),N=len(pts(rows)))
a,b,sd=fit([(d,r) for d,_,r,_ in CORR]); res['CORR']=dict(P1=round(a,1),slope=round(b,1),n=round(-b/10,2),per_doubling=round(-b*math.log10(2),1),sigma=round(sd,1))
# threshold: per-direction rows (rssi measured by X, loss measured by X)
rows=[]
for set_,rs in (('TX0',TX0_S1+TX0_S2),('TX20',TX20)):
    for r in rs:
        if r[3] is not None: rows.append((r[3],r[1],set_,r[0],'A'))
        if r[4] is not None: rows.append((r[4],r[2],set_,r[0],'B'))
good=[x for x in rows if x[0]>=-78]; grey=[x for x in rows if -84<=x[0]<=-79]; bad=[x for x in rows if x[0]<=-85]
res['thr']=dict(n_ge78=len(good),max_loss_ge78=max(x[1] for x in good),grey=sorted(grey),bad=sorted(bad))
for k in ('TX0','TX20'):
    P1,s=res[k]['P1'],res[k]['slope']
    res[k]['d_at_-78']=round(10**((-78-P1)/s),0); res[k]['d_at_-68']=round(10**((-68-P1)/s),0)
# FSPL model
f=2.475e9; lam=3e8/f; fspl1=20*math.log10(4*math.pi/lam)
res['model']=dict(lambda_m=round(lam,4),fspl_1m=round(fspl1,1),fresnel_40m=round(math.sqrt(lam*40/4),2),fresnel_80m=round(math.sqrt(lam*80/4),2),
  d_free_TX0_m90=round(10**((90-fspl1)/20)),gain_ant_impl_TX0=round(np.mean([-57,-56])-(0-fspl1),1),gain_ant_impl_TX20=round(np.mean([-34,-30])-(20-fspl1),1))
side=math.sqrt(100000)
res['cost']={s:dict(cell_nodes=math.ceil(side/s)**2,cost=math.ceil(side/s)**2*40) for s in (10,20,30,40,50)}
# gains TX20 vs TX0 S2 same distances, per direction
g=[]
for r20 in TX20:
    for r0 in TX0_S2:
        if r0[0]==r20[0]:
            for i in (3,4):
                if r0[i] is not None and r20[i] is not None: g.append(r20[i]-r0[i])
res['gain']=dict(values=g,mean=round(float(np.mean(g)),1),min=min(g),max=max(g))
# binomial 95% CI (Wilson) for k/100
def wilson(k,n=100,z=1.96):
    p=k/n; c=(p+z*z/(2*n))/(1+z*z/n); h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n); return round(100*(c-h),1),round(100*(c+h),1)
res['ci']={k:wilson(k) for k in (0,1,2,3,7)}
print(json.dumps(res,indent=1))
json.dump(dict(TX0_S1=TX0_S1,TX0_S2=TX0_S2,TX20=TX20,CORR=CORR,res=res),open('datos_lab1.json','w'),indent=1)
