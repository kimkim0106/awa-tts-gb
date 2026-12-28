import numpy as np, sys, os, json
from scipy.signal import resample_poly
from scipy.io import wavfile
from gbm import *
R1=27; HQ=864
FS=8192; HOP=88
CHK={}
def chk(k,v): CHK[k]=max(CHK.get(k,0),int(np.abs(v).max()))
def rnd(x): return np.floor(np.asarray(x)+.5).astype(int)
# 表の大きさのつまみ (SIZE 環境変数の JSON で上書き)。大きいほど正確。gen.py の表とROMコードもこれに従う
#  rn=正規化の段数  rt=層ごとの倍率 0:全部の答え N:倍率N種の表+足し算  rs=足し戻しの倍率の種類(0:出力ごと)
#  conv,w1,w2,ph=重みの代表値の数  cos=余弦表の振幅の細かさ(1natあたりの段数 8か4)
KNOB=dict(rn=126,rt=0,rs=0,conv=30,w1=12,w2=24,ph=32,cos=8); SMALL=os.environ.get('SMALL')=='1'
if SMALL: KNOB.update(rn=16,rt=16,rs=1,ph=5,cos=4)      # 表を約1/5に。音はほぼ同じで少し遅い
KNOB.update(json.loads(os.environ.get('SIZE','{}')))
def consts():
    m=np.arange(-128,128); p.sq=rnd((m+.5)**2)
    i=np.arange(1400); p.inv=np.clip(rnd(R1*128/np.sqrt(np.maximum(i*256+128,1)/D)),0,255)
    v=np.arange(-128,128)
    p.rt=np.stack([sat8(rnd(v[None]*(1+p.g[l])[:,None]+p.b[l][:,None]*R1)) for l in range(12)]) # l,d,v+128
    p.fe=rnd(p.sedw*256); p.fd=rnd(p.sddw*1024)
    k=8*HQ*32/R1
    p.fe2=rnd(p.sew2*p.sew1[0]*k); p.fd2=rnd(p.sdw2*p.sdw1[0]*k)
    consts_fast()
    assert max(p.fe.max(),p.fd.max(),p.fe2.max(),p.fd2.max())<256
def consts_fast():
    # rn表: 1/rms を対数126段に量子化
    r=np.exp(np.linspace(np.log(13.),np.log(129.),KNOB['rn'])); p.rnr=r; m=np.arange(-128,128)+.5
    if KNOB['rt']:         # r = sat(x*(1+g) + b) を 倍率の表 + 足し算 で
        c,k=snap(1+p.g,KNOB['rt']); x=np.arange(-128,128); ks=np.unique(k[k!=0]); p.RTb=rnd(p.b*R1)
        p.RTt=np.stack([np.clip(rnd(x*np.sign(q)*c[abs(q)-1]),-127,127) for q in ks]); p.RTk=np.where(k==0,-1,np.searchsorted(ks,k))   # 符号ごとに別の表
        p.rt=np.stack([np.stack([sat8((p.RTt[p.RTk[l,d]] if p.RTk[l,d]>=0 else 0*x)+p.RTb[l,d]) for d in range(D)]) for l in range(12)])
    p.RN=np.clip(rnd(m[None]*R1/r[:,None]),-127,127)
    i=np.arange(1400); rms=np.sqrt(np.maximum(i*256+128,1)/D); p.RNI=np.abs(np.log(rms)[:,None]-np.log(r)[None]).argmin(1)
    # ---- デコーダの8bit積和: 積を表引きで丸めてから8bitで足す。最終値が±127に収まる倍率を選ぶ
    c_=json.load(open(os.path.dirname(os.path.abspath(__file__))+f'/calib_{MODEL}.json')); p.CS=c_['CS']; p.AS=c_['AS']                                    # ct と a の縮尺
    p.C8,p.C8k=snap(p.ddw*p.sddw[:,None]/p.CS,KNOB['conv'])        # 倍率の代表値と、各重みの番号(符号付き, 0=なし)
    p.W18,p.W18k=snap(p.dw1/p.AS*p.CS,KNOB['w1'])
    amax=np.array(c_['amax'],float)                                     # 出力の大きさの上限。ランダムな180文の最大が 98/127 になる値
    fr=lambda g:p.sdw2*p.sdw1[0]*8*HQ/R1*p.AS/8/g
    g=112./amax*p.AS/8; v=np.arange(-128,128); f_=fr(g); p.RSk=np.arange(D)
    if KNOB['rs']:         # 足し戻しの倍率を N 種に揃える(大きい側へ丸め、重み側で帳尻を合わせる)
        lv=np.exp(np.linspace(np.log(f_.max()),np.log(f_[f_>0].min()),KNOB['rs']))[::-1]; p.RSk=np.array([int(np.searchsorted(lv,x*(1-1e-9))) if x>0 else 0 for x in f_]); g=np.where(f_>0,g*f_/lv[p.RSk],g); f_=lv
    fr=f_; p.W28,p.W28k=snap(p.dw2*g[None],KNOB['w2'])
    p.RS8=np.stack([rnd(v*x) for x in fr])
def snap(W,n):
    """重みの大きさを n 種類以下の代表値にまとめる"""
    v=np.sort(np.abs(W[W!=0])); u=v[np.r_[True,np.diff(v)>1e-6*v[1:]]]
    if len(u)<=n: c=u
    else:
        c=np.exp(np.linspace(np.log(u[0]),np.log(u[-1]),n))
        for _ in range(60):
            k=np.abs(np.log(v)[:,None]-np.log(c)[None]).argmin(1); c=np.array([v[k==i].mean() if (k==i).any() else c[i] for i in range(n)])
    k=np.abs(np.abs(W)[...,None]-c).argmin(-1); return c,np.where(W==0,0,np.sign(W)*(k+1)).astype(int)
def w8(x): return ((np.asarray(x)+128)&255)-128
def mm8(x,c,K,name=None):
    """x[T,in](8bit), K[in,out] -> 8bitの積和。負の重みは -x で表を引く"""
    s=np.zeros((len(x),K.shape[1]),int)
    for i in range(K.shape[0]):
        for sg in (1,-1):
            o_=np.nonzero(K[i]*sg>0)[0]
            if len(o_): s[:,o_]+=rnd(w8(sg*x[:,i])[:,None]*c[np.abs(K[i][o_])-1][None])
    if name: chk(name,s)
    return w8(s)
def norm(h):
    """h:int16[T,D] -> int8 (1.0=R1)"""
    orv=np.bitwise_or.reduce(np.where(h<0,~h,h),axis=1)
    m=np.empty(h.shape,int)
    sh=np.zeros(len(h),int)
    for i,o in enumerate(orv):
        s=0
        while s<14 and not ((o<<s)&0x4000): s+=1
        sh[i]=s
    m=(h<<sh[:,None])>>8
    S=p.sq[m+128].sum(1)
    return p.RN[p.RNI[S>>8][:,None],m+128]
def stack_i(h,off,n,dw,fdw,kd,w1,w2,f2):
    K=dw.shape[1];hk=K//2;T=len(h); dec=kd==10
    for l in range(n):
        r=np.take_along_axis(p.rt[off+l].T,norm(h)+128,0)
        acc=np.zeros((T,D),int);dil=1<<(l%3)
        for j in range(K):
            s=np.arange(T)+(j-hk)*dil; ok=(s>=0)&(s<T)
            if dec:
                k=p.C8k[:,j]; acc[ok]+=np.where(k==0,0,np.sign(k)*rnd(r[s[ok]]*p.C8[np.abs(k)-1]))
            else: acc[ok]+=r[s[ok]]*dw[:,j]
        if dec:
            chk('ct8',acc); a=np.maximum(mm8(w8(acc),p.W18,p.W18k,'a8'),0); a2=mm8(a,p.W28,p.W28k,'r8')
            h=h+np.take_along_axis(p.RS8[p.RSk].T,a2+128,0); chk('hdec',h); continue
        ct=sat8(np.sign(acc)*((np.abs(acc)*fdw+(1<<kd>>1))>>kd))
        a=np.minimum(np.maximum(ct@w1+4,0)>>3,254); a2=a@w2
        h=h+np.sign(a2)*((np.abs(a2)*f2+16)>>5)
    return norm(h)
def net(o):
    x=np.concatenate([o['art'][o['ids']],rnd(o['pros']*64)/64],1)@o['in_proj']
    h8=norm(rnd(x*1024)); p_h=stack_i(h8*32,0,4,p.edw,p.fe,8,p.ew1,p.ew2,p.fe2)
    di=o['dur'];L=len(di);ix=np.repeat(np.arange(L),di);off=np.concatenate([np.arange(d) for d in di]);d=di[ix]
    xp=np.stack([(off+.5)/d,1-(off+.5)/d,np.log1p(d)*.25,np.minimum(np.minimum(off,d-1-off),8)*.125],1)
    hs=p_h[ix]*64+rnd(xp@o['pos']*R1*64)
    hd=stack_i(norm(hs)*32,4,8,p.ddw,p.fd,10,p.dw1,p.dw2,p.fd2)
    return p_h,hd
def basis(N):
    """各ビンの logmag / 最小位相 を cep係数の線形写像で (24k full band 512点で計算)"""
    M=2048;h=M//2;f=np.arange(h+1)*12000/h
    th=np.log1p(f/700)/np.log1p(12000/700)*np.pi
    B=np.cos(np.arange(p.nh)[:,None]*th) # 24 x h+1
    c=np.fft.irfft(B,axis=1); mp=np.zeros((p.nh,M)); mp[:,0]=c[:,0];mp[:,1:h]=2*c[:,1:h];mp[:,h]=c[:,h]
    ph=np.fft.rfft(mp,axis=1).imag
    fb=np.arange(N//2+1)*FS/N
    ii=lambda A:np.stack([np.interp(fb,f,a) for a in A])
    thb=np.log1p(fb/700)/np.log1p(12000/700)*np.pi
    gp=p.o['glottal_phase'];w=2*np.pi*fb/24000
    # ch[1+i]-=v, ch[-1-i]+=v  -> phase += 2 v sin(n w)
    gl=sum(2*gp[i]/(1+(i+1)/4)*np.sin((i+1)*w) for i in range(16))
    return ii(B),ii(ph),np.cos(np.arange(p.nn)[:,None]*thb),gl
def spec(hd,N):
    o=p.o;B,Ph,Bn,gl=basis(N)
    sv=np.array([3.]+[1.5/(1+.25*k) for k in range(1,24)]); sn=np.array([2.5]+[1.2/(1+.28*k) for k in range(1,12)])
    mm=o['mcep_mean']
    Wv=o['out_v']*sv;Wn=o['out_n']*sn
    return (hd@Wv+mm[:24])@B,(hd@Wv+mm[:24])@Ph+gl,(hd@Wn+mm[24:36])@Bn
def synth_f(hd,f0,N,rng=np.random.default_rng(0),frac=2):
    lm,ph,ln=spec(hd,N);T=len(hd);buf=np.zeros(T*HOP+1024);pos=0.;amp=np.exp(np.clip(lm,-14,6));an=np.exp(np.clip(ln,-14,6))
    PRE=N//8
    amp[:,0]=0
    H=amp*np.exp(1j*ph);H[:,-1]=H[:,-1].real
    hv=np.roll(np.fft.irfft(H,axis=1),PRE,axis=1); hn=np.roll(np.fft.irfft(an,axis=1),16,axis=1)[:,:32]
    for t in range(T):
        P_=FS/200*np.exp(-f0[t]);a=1.03*np.sqrt(P_*3)/3
        while pos<(t+1)*HOP:
            q=np.floor(pos*frac)/frac;i=int(q);fr=q-i
            buf[i:i+N]+=a*(1-fr)*hv[t];buf[i+1:i+1+N]+=a*fr*hv[t]
            pos+=P_
        for k in range(HOP//4):
            i=t*HOP+k*4+rng.integers(4); buf[i:i+32]+=1.155*rng.choice([-1,1])*hn[t]
    return buf
def melspec(x,fs):
    n=int(.032*fs);n+=n&1;hop=fs/100;w=np.hanning(n);F=int((len(x)-n)/hop)
    S=np.abs(np.fft.rfft(np.stack([x[int(i*hop):int(i*hop)+n]*w for i in range(F)]),axis=1))**2
    f=np.fft.rfftfreq(n,1/fs);e=700*(np.expm1(np.linspace(0,np.log1p(3900/700),30)))
    fb=np.stack([np.maximum(0,np.minimum((f-e[i])/(e[i+1]-e[i]),(e[i+2]-f)/(e[i+2]-e[i+1]))) for i in range(28)],1)
    return 10*np.log10(S@fb/n+1e-9)
def dist(a,fa,b,fb):
    A=melspec(a,fa);B=melspec(b,fb);
    n=min(len(A),len(B));i=np.linspace(0,len(A)-1,n).astype(int);j=np.linspace(0,len(B)-1,n).astype(int);A=A[i];B=B[j]
    act=A.max(1)>A.max()-35; g=np.median((A-B)[act]); d=np.maximum(A,A.max()-50)-np.maximum(B+g,A.max()-50)
    return np.sqrt((d[act]**2).mean()),g
if __name__=='__main__':
    build(dump(SENT[0]));consts()
    for i,s in enumerate(SENT):
        o=dump(s,f'ref{i}.wav'); 
        ph,hd=net(o)
        fs,ref=wavfile.read(f'ref{i}.wav');ref=resample_poly(ref/32768.,FS,24000)
        e=hd/R1-o['hd']; r=[f"enc err {np.sqrt(((ph/R1-o['h'])**2).mean()):.3f} dec err {np.sqrt((e**2).mean()):.3f}"]
        for nm,H in(('float',o['hd']),('int',hd/R1)):
            for N in(64,128): r.append(f"{nm}{N}: %.2fdB g%.1f"%dist(ref,FS,synth_f(H,o['f0'],N),FS))
        print(r)
    print(CHK)
