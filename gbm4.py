# 最終仕様: ROM と 1bit も違わないはずの参照モデル
import gbm3
from gbm3 import *
TMAX=736
def tw(k): return np.cos(np.pi*k/32)
def consts4():
    consts3(); o=p.o
    B,Ph,Bn,gl=basis(64)
    sv=np.array([3.]+[1.5/(1+.25*k) for k in range(1,24)]); sn=np.array([2.5]+[1.2/(1+.28*k) for k in range(1,12)]); mm=o['mcep_mean']
    Wl=(o['out_v']*sv)@B; Wp=(o['out_v']*sv)@Ph; Wn=((o['out_n']*sn)@Bn)[:,::2]
    bl=mm[:24]@B; bp=mm[:24]@Ph+gl; bn=(mm[24:36]@Bn)[::2]+np.log(1.155/(1.03*np.sqrt(FS/200*3)/3))
    p.K=5
    f=2**p.K; rb=f/2
    p.OUT=rnd(np.concatenate([Wl*16,Wp*256/2/np.pi,Wn*16,o['f0_d'][:,None]*128],1)/R1*f)
    p.OUTB=rnd(np.concatenate([bl*16,np.angle(np.exp(1j*bp))*256/2/np.pi,bn*16,[o['f0_bias'][0]*128-64]])*f+rb)
    # 位相は 256で1周なので8bitの折り返しで足せる。列0-10 と 11-21 は別バンクなので代表値も別
    Wph=Wp*256/2/np.pi/R1; Wph=np.where(np.abs(Wph)*127<.5,0,Wph); p.PH8=[snap(Wph[:11],32),snap(Wph[11:],32)]; p.PHB=rnd(np.angle(np.exp(1j*bp))*256/2/np.pi)&255
    p.OUT[:,33:66]=0
    p.AMAX=930; p.E=rnd(p.AMAX*np.exp((np.arange(256)-255)/16))
    p.comp=comp_table(top=12)
    x=np.arange(-128,128)*512/32768.; q=rnd(15*np.tanh(x*2.15)); p.q5=q; p.TQ=(((q+16)>>1)<<4)|((q+15)>>1)
    st=np.array([0]+[65536//d if d>1 else 65535 for d in range(1,256)]); p.STEP=st
    p.DL=np.array([[(int(v)*int(s))>>16 for v in p.POSr] for s in st]); p.ST0=p.POSc+(p.DL>>1)
    hi=np.arange(-128,128); p.TS=np.stack([rnd(hi*256*tw(k)) for k in range(16)]); p.TU=np.stack([rnd(np.arange(256)*tw(k)) for k in range(16)])
def wrap(x): return ((np.asarray(x)+32768)&65535)-32768
def tmul(k,x): return p.TS[k][(x>>8)+128]+p.TU[k][x&255]
def ifft64(re,im):
    """DIF, 出力はビット反転順のまま"""
    re=re.copy();im=im.copy();ln=64;mx=0
    while ln>1:
        hf=ln//2
        for j in range(hf):
            k=j*(64//ln); a=np.arange(j,64,ln);b=a+hf
            dr=re[a]-re[b];di=im[a]-im[b];re[a]=re[a]+re[b];im[a]=im[a]+im[b]
            if k==16: dr,di=-di,dr
            elif k>16: k-=16; dr,di=-(tmul(k,di)+tmul(16-k,dr)),tmul(k,dr)-tmul(16-k,di)
            elif k: dr,di=tmul(k,dr)-tmul(16-k,di),tmul(16-k,dr)+tmul(k,di)
            re[b]=dr;im[b]=di; mx=max(mx,abs(re).max(),abs(im).max())
        ln=hf
    chk('fft',mx); return re,im
BR=np.array([int(f'{i:06b}'[::-1],2) for i in range(64)])
HOLD=(90,3)      # (0,1) なら毎コマ計算
def pick(hd):
    """声の形を計算し直すコマを選ぶ。前に計算したコマとの差(L1)が HOLD[0] 以下なら最大 HOLD[1]-1 コマ使い回す"""
    src=np.zeros(len(hd),int);last=0
    for t in range(len(hd)):
        if t and t-last<HOLD[1] and np.abs(hd[t]-hd[last]).sum()<=HOLD[0]: pass
        else: last=t
        src[t]=last
    return src
def run(ids,pros64,dbg=None,fdur=None):
    L=len(ids);d_={}
    x=p.EMB[ids]+pros64@p.PR; chk('x',x)
    ph=stack_i(norm(x)*32,0,4,p.edw,p.fe,8,p.ew1,p.ew2,p.fe2)
    z=np.concatenate([ph,pros64],1)@p.PH; chk('ph',z)
    d0=z[:,0]+p.DB[ids]; d0=np.clip(d0>>5,0,255); on=~np.isin(ids,[3,5,6,7])|(z[:,1]+p.DB1>0)
    dur=np.where(on,p.durt[d0],0); q=sat8((z[:,2:]+16)>>5)
    if fdur is not None: dur=fdur
    fr=[];mac=[]
    for i in range(L):
        di=int(dur[i])
        if di==0: continue
        st=ph[i]*64+p.ST0[di]; r16=int(p.STEP[di])>>1
        for off in range(di):
            if len(fr)>=TMAX: break
            e=min(off,di-1-off,8); fr.append(st+p.POSe[e]); st=st+p.DL[di]
            b=p.BZ[r16>>8]; s=sum(int(np.sign(q[i][c]))*(abs(int(q[i][c]))*int(b[c])) for c in range(3))
            mac.append(int(np.clip((s+128)>>8,-127,127))); r16=(r16+int(p.STEP[di]))&65535
    h=np.array(fr);chk('hs',h);T=len(h);mac=np.array(mac)
    hd=stack_i(norm(h)*32,4,8,p.ddw,p.fd,10,p.dw1,p.dw2,p.fd2)
    src=pick(hd); d_['src']=src
    z=hd@p.OUT+p.OUTB; chk('z',z); zk=z>>p.K
    lm=np.clip(zk[:,:33],-112,112);pp=(mm8(hd[:,:11],*p.PH8[0])+mm8(hd[:,11:],*p.PH8[1])+p.PHB)&255;ln=np.clip(zk[:,66:83],-112,112);fd=zk[:,83]
    lm,pp,ln,fd=lm[src],pp[src],ln[src],fd[src]
    pad=np.concatenate([np.zeros(5,int),mac,np.zeros(5,int)]); acc=sum(p.SM[k]*pad[k:k+T] for k in range(11)); chk('sm',acc)
    f0=np.clip((((acc>>2)*15)>>8)+fd,-127,127)
    buf=np.zeros(T*HOP+400,int);pos=0;seed=1;irs=[]
    for t in range(T):
        if src[t]==t: fk=f0[t]>>4      # 省いたコマは波形をそのまま使い回す
        a=lm[t]-fk; mx=max(a[1:].max(),ln[t].max()); cm=int(p.comp[mx+128])
        iv=np.maximum(cm-(mx-a),0); inn=np.maximum(cm-(mx-ln[t]),0); iv[0]=0
        inn=np.stack([inn,np.append((inn[:-1]+inn[1:])>>1,0)],1).ravel()[:33]
        c=p.E[np.maximum(iv-p.LC[pp[t]],0)]*np.where((pp[t]+64)&128,-1,1); s=p.E[np.maximum(iv-p.LC[(pp[t]-64)&255],0)]*np.where(pp[t]&128,-1,1)
        s[32]=0; n=p.E[inn]
        re=np.zeros(64,int);im=np.zeros(64,int); re[:33]=c;im[:33]=s+n
        re[33:]=c[1:32][::-1];im[33:]=(n-s)[1:32][::-1]
        if t==40: d_.update(X=(re.copy(),im.copy()),iv=iv,inn=inn)
        re,im=ifft64(re,im)
        hv=re[BR][(np.arange(64)-8)&63]; hn=im[BR][(np.arange(32)-16)&63]
        if t==40: d_.update(hv=hv,hn=hn)
        chk('ir',np.r_[hv,hn])
        while pos<(HOP*2)<<8:
            i=t*HOP+(pos>>9)
            if pos&256: buf[i:i+65]+=(np.append(hv,0)+np.append(0,hv))>>1
            else: buf[i:i+64]+=hv
            pos+=int(p.PER[f0[t]+128])
        pos-=(HOP*2)<<8
        for k in range(22):
            seed=(seed*5+0x3611)&0xffff; r=seed>>8
            i=t*HOP+k*4+(r&3); buf[i:i+32]+=hn if r&4 else -hn
    chk('buf',buf); buf=buf[:T*HOP]; v=np.clip(buf,-16384,16383); ix=((v*2)>>8)+128
    out=p.TQ[ix]
    d_.update(ph=ph,dur=dur,q=q,hs=h,hd=hd,mac=mac,f0=f0,z=z,buf=buf,out=out,q5=p.q5[ix],x=x)
    if dbg is not None: dbg.update(d_)
    return p.q5[ix]
def save5(fn,q): wavfile.write(fn,FS,(q/15*.85*32767).astype(np.int16))
def init():
    build(dump(SENT[0],'ref0.wav'));consts4()
if __name__=='__main__':
    init()
    print('OUT max',abs(p.OUT).max(),'MACs',np.ceil(abs(p.OUT)/15).sum(),'nnz',(p.OUT!=0).sum())
    for i,s in enumerate(SENT):
        o=dump(s,f'ref{i}.wav');fs,ref=wavfile.read(f'ref{i}.wav');rr=resample_poly(ref/32768.,FS,24000)
        g={}; q=run(o['ids'],rnd(o['pros']*64),g,fdur=o['dur']); print(len(o['dur']),o['dur'].sum(),'16bit %.2f 5bit %.2f'%(ed(rr,g['buf'][8:].astype(float))[0],ed(rr,q[8:].astype(float)*1000)[0]),'rms5 %.1f clip %.3f'%(q[abs(q)>1].std(),(abs(q)==15).mean()))
        save5(f'gb{i}.wav',run(o['ids'],rnd(o['pros']*64)))
    print(CHK)
    a=[]
    for i in range(3):
        _,r=wavfile.read(f'ref{i}.wav');_,g=wavfile.read(f'gb{i}.wav'); a+=[r/32768.,np.zeros(9600),resample_poly(g/32768.,24000,FS)*.6,np.zeros(16000)]
    wavfile.write('compare.wav',24000,(np.clip(np.concatenate(a),-1,1)*32767).astype(np.int16))
