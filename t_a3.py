from test import *
for i in(2,3):
    a=-np.fromfile(f'out/s{i}_audio','<i2').reshape(-1,2)[:,0].astype(float)
    o=dump(SENT[i]);q=run(o['ids'],rnd(o['pros']*64)).astype(float)
    t=np.arange(int(len(q)/FS*48000))/48000; r=q[np.minimum((t*FS).astype(int),len(q)-1)]
    res=[]
    for s in range(4800,len(r)-6000,7200):
        y=r[s:s+3600]
        if y.std()<1: continue
        res.append(max((round(float(np.corrcoef(a[s+l:s+l+3600],y)[0,1]),3),l) for l in range(-50,400)))
    print(i,res)
    s=36000;l=max((np.corrcoef(a[s+l:s+l+2400],r[s:s+2400])[0,1],l) for l in range(-50,400))[1]; print(np.round(a[s+l:s+l+96:3]/100).astype(int)); print(r[s:s+96:3].astype(int))
