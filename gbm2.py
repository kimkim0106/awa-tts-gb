import numpy as np, sys
from scipy.signal import resample_poly
from scipy.io import wavfile
from gbm import *
R1=27; HQ=864
FS=8192; HOP=88
CHK={}
def chk(k,v): CHK[k]=max(CHK.get(k,0),int(np.abs(v).max()))
def rnd(x): return np.floor(np.asarray(x)+.5).astype(int)
def consts():
    m=np.arange(-128,128); p.sq=rnd((m+.5)**2)
    i=np.arange(1400); p.inv=np.clip(rnd(R1*128/np.sqrt(np.maximum(i*256+128,1)/22)),0,255)
    v=np.arange(-128,128)
    p.rt=np.stack([sat8(rnd(v[None]*(1+p.g[l])[:,None]+p.b[l][:,None]*R1)) for l in range(12)]) # l,d,v+128
    p.fe=rnd(p.sedw*256); p.fd=rnd(p.sddw*1024)
    k=8*HQ*32/R1
    p.fe2=rnd(p.sew2*p.sew1[0]*k); p.fd2=rnd(p.sdw2*p.sdw1[0]*k)
    consts_fast()
    assert max(p.fe.max(),p.fd.max(),p.fe2.max(),p.fd2.max())<256
def consts_fast():
    # rn表: 1/rms を対数126段に量子化
    r=np.exp(np.linspace(np.log(13.),np.log(129.),126)); p.rnr=r; m=np.arange(-128,128)+.5
    p.RN=np.clip(rnd(m[None]*R1/r[:,None]),-127,127)
    i=np.arange(1400); rms=np.sqrt(np.maximum(i*256+128,1)/22); p.RNI=np.abs(np.log(rms)[:,None]-np.log(r)[None]).argmin(1)
    lo=np.arange(256);hi=np.arange(-128,128)
    p.CTL=np.stack([rnd(lo*f*128) for f in p.sddw]); p.CTH=np.stack([np.clip(rnd(hi*256*f*128)+64,-20000,20000) for f in p.sddw])
    f=p.sdw2*p.sdw1[0]*8*HQ/R1; p.RSL=np.stack([rnd(lo*x) for x in f]); p.RSH=np.stack([np.clip(rnd(hi*256*x),-32768,32767) for x in f])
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
    K=dw.shape[1];hk=K//2;T=len(h)
    for l in range(n):
        rn_=norm(h); chk('rn',rn_)
        r=np.take_along_axis(p.rt[off+l].T,rn_+128,0)
        acc=np.zeros((T,D),int);dil=1<<(l%3)
        for j in range(K):
            s=np.arange(T)+(j-hk)*dil; ok=(s>=0)&(s<T); acc[ok]+=r[s[ok]]*dw[:,j]
        chk('cacc',acc)
        if kd==10: ct=sat8((np.stack([p.CTH[d][(acc[:,d]>>8)+128]+p.CTL[d][acc[:,d]&255] for d in range(D)],1))>>7)
        else: ct=sat8(np.sign(acc)*((np.abs(acc)*fdw+(1<<kd>>1))>>kd))
        a1=ct@w1; chk('a1',a1)
        a=np.minimum(np.maximum(a1+4,0)>>3,254); chk('a',a)
        a2=a@w2; chk('a2',a2)
        if kd==10: h=h+np.stack([p.RSH[d][(a2[:,d]>>8)+128]+p.RSL[d][a2[:,d]&255] for d in range(D)],1); chk('hdec',h)
        else: h=h+np.sign(a2)*((np.abs(a2)*f2+16)>>5); chk('h',h)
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
    B=np.cos(np.arange(24)[:,None]*th) # 24 x h+1
    c=np.fft.irfft(B,axis=1); mp=np.zeros((24,M)); mp[:,0]=c[:,0];mp[:,1:h]=2*c[:,1:h];mp[:,h]=c[:,h]
    ph=np.fft.rfft(mp,axis=1).imag
    fb=np.arange(N//2+1)*FS/N
    ii=lambda A:np.stack([np.interp(fb,f,a) for a in A])
    thb=np.log1p(fb/700)/np.log1p(12000/700)*np.pi
    gp=p.o['glottal_phase'];w=2*np.pi*fb/24000
    # ch[1+i]-=v, ch[-1-i]+=v  -> phase += 2 v sin(n w)
    gl=sum(2*gp[i]/(1+(i+1)/4)*np.sin((i+1)*w) for i in range(16))
    return ii(B),ii(ph),np.cos(np.arange(12)[:,None]*thb),gl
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
