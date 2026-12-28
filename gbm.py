# ゲームボーイ版と同じ整数演算をする参照モデル
import numpy as np
from common import dump,MODEL
R1=28; HQ=28*64; D={'2kb':22,'754b':16}[MODEL]
SENT=["はじめまして。きょうはいいてんきですね。","あさのえきわ/ひとがおおくて、かいさつを/でるまでに/ごふんも/かかった。","すもももももももものうち。","げーむぼーいで/しゃべっています!","とうきょうとっきょ/きょかきょく?","ぴかちゅう、きみにきめた!"]
def sat8(x): return np.clip(x,-127,127)
def intify(w,axis):
    """w を グループ毎に 整数q × scale に戻す"""
    w=w.astype(float); q=np.zeros(w.shape,int)
    grp=[np.index_exp[:]] if axis is None else ([np.index_exp[:,j] for j in range(w.shape[1])] if axis==0 else [np.index_exp[i] for i in range(w.shape[0])])
    sc=[]
    for g in grp:
        v=w[g]; mx=np.abs(v).max()
        if mx==0: sc.append(0.);continue
        for k in range(1,16):
            r=v/mx*k
            if np.abs(r-np.round(r)).max()<2e-3*k/ k**0.5+1e-3: break
        else: raise Exception('intify')
        q[g]=np.round(r).astype(int); sc.append(mx/k)
    return q,np.array(sc)
class P: pass
p=P()
def build(o):
    p.o=o; p.nh=o['out_v'].shape[1]; p.nn=o['out_n'].shape[1]
    p.edw,p.sedw=intify(o['edw'],1); p.ew1,p.sew1=intify(o['ew1'],None); p.ew2,p.sew2=intify(o['ew2'],0)
    p.ddw,p.sddw=intify(o['ddw'],1); p.dw1,p.sdw1=intify(o['dw1'],None); p.dw2,p.sdw2=intify(o['dw2'],0)
    p.g=o['gb'][:12]; p.b=o['gb'][12:]
if __name__=='__main__':
    o=dump(SENT[0]); build(o)
    for n in ['edw','ew1','ew2','ddw','dw1','dw2']: print(n,'max|q|',abs(getattr(p,n)).max(),'nnz',(getattr(p,n)!=0).sum(),'scale',np.round(getattr(p,'s'+n),4))
    print('g',p.g.min(),p.g.max(),'b',p.b.min(),p.b.max())
    # float で層を回して範囲を測る
    rng={}
    def note(k,v): rng[k]=max(rng.get(k,0),np.abs(v).max())
    def rn(h): return h/np.sqrt((h**2).mean(1,keepdims=True)+1.2e-7)
    def stack(h,off,n,dw,w1,w2,tag):
        k=dw.shape[1];hk=k//2
        for l in range(n):
            r=rn(h)*(1+p.g[off+l])+p.b[off+l]; note(tag+'r',r)
            T=len(h);c=np.zeros_like(h);dil=1<<(l%3)
            for j in range(k):
                s=np.arange(T)+(j-hk)*dil; ok=(s>=0)&(s<T); c[ok]+=r[s[ok]]*dw[:,j]
            note(tag+'c',c); a=np.maximum(c@w1,0); note(tag+'a',a); rng.setdefault(tag+'act',[]).append((a>0).mean())
            h=h+a@w2; note(tag+'h',h)
        return rn(h)
    for s in SENT:
        o=dump(s); 
        x=np.concatenate([o['art'][o['ids']],o['pros']],1)@o['in_proj']; h=stack(rn(x),0,4,o['edw'],o['ew1'],o['ew2'],'e')
        e1=np.abs(h-o['h']).max()
        L=len(h);ix=np.repeat(np.arange(L),o['dur']);di=o['dur'][ix];off=np.concatenate([np.arange(d) for d in o['dur']])
        xp=np.stack([(off+.5)/di,1-(off+.5)/di,np.log1p(di)*.25,np.minimum(np.minimum(off,di-1-off),8)*.125],1)
        hs=h[ix]+xp@o['pos']; note('exp',hs); hd=stack(rn(hs),4,8,o['ddw'],o['dw1'],o['dw2'],'d')
        print(len(hd),'err enc %.4f dec %.4f'%(e1,np.abs(hd-o['hd']).max()))
    print({k:(round(float(np.mean(v)),3)) for k,v in rng.items()})
