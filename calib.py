# デコーダの8bit積和の倍率を決める。ランダムな文で最大値を測り、範囲の8割弱に収める → calib_<MODEL>.json
import sys,json,random,re
import common
F=f'calib_{common.MODEL}.json'
if '--init' in sys.argv: json.dump(dict(CS=1.65,AS=19.,amax=[9000]*{'2kb':22,'754b':16}[common.MODEL]),open(F,'w'))
import gbm2,gbm4
from gbm4 import *
src=open('t_margin.py').read(); exec(src[src.index("K='"):src.index("CHK.clear()")],globals())
def text(rg):
    s=''
    for _ in range(rg.randint(1,30)):
        s+=rg.choice(K) if rg.random()<.75 else rg.choice(Y); q=rg.random(); s+="'" if q<.06 else '/' if q<.12 else '、' if q<.17 else ''
    return s+rg.choice(['','。','?','!','、'])
rg=random.Random(77); O=[]
for _ in range(60): o=dump(text(rg)); O.append((o['ids'],rnd(o['pros']*64)))
orig=gbm2.mm8
for it in range(3):
    c=json.load(open(F)); init(); CHK.clear(); M=np.zeros(D)
    def rec(x,cc,Kx,name=None):
        if name=='r8': np.maximum(M,np.abs(x@np.where(Kx==0,0,np.sign(Kx)*cc[np.abs(Kx)-1])).max(0),out=M)
        return orig(x,cc,Kx,name)
    gbm2.mm8=rec
    for x in O: run(*x)
    gbm2.mm8=orig; print(it,{k:CHK[k] for k in('ct8','a8','r8','hdec','voice','z','ph','x','hs')})
    c['CS']*=CHK['ct8']/100; c['AS']*=CHK['a8']/100; c['amax']=(np.array(c['amax'])*np.maximum(M,1)/97).round(1).tolist()
    json.dump(c,open(F,'w'))
print(c)
