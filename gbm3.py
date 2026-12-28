from gbm2 import *
from t2 import ed,env
N=64
def consts3():
    consts(); o=p.o
    B,Ph,Bn,gl=basis(N)
    sv=np.array([3.]+[1.5/(1+.25*k) for k in range(1,p.nh)]); sn=np.array([2.5]+[1.2/(1+.28*k) for k in range(1,p.nn)]); mm=o['mcep_mean']
    Wl=(o['out_v']*sv)@B; Wp=(o['out_v']*sv)@Ph; Wn=((o['out_n']*sn)@Bn)[:,::2]
    bl=mm[:p.nh]@B; bp=mm[:p.nh]@Ph+gl; bn=(mm[p.nh:p.nh+p.nn]@Bn)[::2]+np.log(1.155/(1.03*np.sqrt(FS/200*3)/3))
    # 出力順: logmag 33, 位相 33, 雑音 17, f0微細 1
    p.KL,p.KP,p.KN,p.KF=6,6,6,6
    U=lambda W,u,k:rnd(W*u/R1*2**k)
    p.OUT=np.concatenate([U(Wl,16,p.KL),U(Wp,256/2/np.pi,p.KP),U(Wn,16,p.KN),U(o['f0_d'][:,None],128,p.KF)],1)
    Bz=lambda b,u,k:rnd(b*u*2**k+2**(k-1))
    p.OUTB=np.concatenate([Bz(bl,16,p.KL),Bz(np.angle(np.exp(1j*bp)),256/2/np.pi,p.KP),Bz(bn,16,p.KN),Bz(np.array([o['f0_bias'][0]]),128,p.KF)])
    # 音素レベル行列 [h8(22), pros(16)] -> dur0,dur1,q0,q1,q2
    t=[float(np.clip(np.log1p(np.exp(x)),.15,5)) for x in o['f0_tau']]; k_=np.arange(-5,6); p.SM=rnd(15*np.exp(-np.abs(k_)/np.where(k_<0,t[0],t[1])))
    p.DU=40; p.FU=128*1024/15/p.SM.sum()      # f0 の単位。平滑化のあと (acc>>2)*15>>8 で 1/128 になる
    Wh=np.concatenate([o['dur_w'],o['f0_h']],1); Wq=np.concatenate([o['dur_lin'],o['f0_lin']],1)
    u=np.array([p.DU*32,p.DU*32,p.FU*32,p.FU*32,p.FU*32])
    p.PH=np.concatenate([rnd(Wh*u/R1),rnd(Wq*u/64)])
    b56=o['bd56']; p.DB=rnd((b56+o['durb'][0])*p.DU*32+16); p.DB1=int(rnd(o['durb'][1]*p.DU*32))
    p.durt=np.clip(rnd(np.expm1(np.arange(256)/p.DU)),1,127)      # 1音素の上限 127コマ(1.4秒)
    # 入力 1024=1.0 : art@in_proj は音素毎の表, pros は行列
    p.EMB=rnd(o['art']@o['in_proj'][:24]*1024); p.PR=rnd(o['in_proj'][24:]*1024/64)
    pos=o['pos']*R1*64; p.POSc=rnd(pos[1][None]+np.log1p(np.arange(256))[:,None]*.25*pos[2]); p.POSr=rnd(pos[0]-pos[1]); p.POSe=rnd(np.arange(9)[:,None]*.125*pos[3])
    r=(np.arange(256)+.5)/256; p.BZ=np.stack([rnd((1-r)**2*255),rnd(2*r*(1-r)*255),rnd(r*r*255)],1)

    p.SMF=int(rnd(128/p.FU/p.SM.sum()*2**14*1.0)) # acc*SMF>>14
    F=np.arange(-128,128)/128.; p.PER=rnd(2*FS/200*np.exp(-(F+.5))*256) # f0 index = F-64, 半サンプル単位8.8
    p.AMAX=2500
    p.E=rnd(p.AMAX*np.exp((np.arange(256)-255)/16)); p.E[:80]=0
    ph=np.arange(256)*2*np.pi/256; p.LC=np.clip(rnd(-16*np.log(np.maximum(np.abs(np.cos(ph)),1e-9))),0,255)
def comp_table(top=10,ratio=.5,knee=5.0,exp_=1.6):
    # Lmax(符号付, 1/16nat) -> 目標 index
    x=np.arange(-128,128); d=(top-x)/16. # nat below top
    y=np.where(d<0,0,np.where(d<knee,d*ratio,knee*ratio+(d-knee)*exp_))
    return np.clip(rnd(255-y*16),0,255)
def pros_dur(o,ph):
    x=np.concatenate([ph,rnd(o['pros']*64)],1)@p.PH
    d0=np.clip((x[:,0]+p.DB[o['ids']])>>5,0,255); d1=x[:,1]+p.DB1
    on=~np.isin(o['ids'],[3,5,6,7])|(d1>0)
    dur=np.where(on,p.durt[d0],0)
    q=sat8((x[:,2:]+16)>>5)
    return dur,q
def full(o,comp=None,shape=True,dbg=None,fdur=False,gain=2):
    ids=o['ids'];L=len(ids)
    x=p.EMB[ids]+rnd(o['pros']*64)@p.PR; chk('x',x)
    ph=stack_i(norm(x)*32,0,4,p.edw,p.fe,8,p.ew1,p.ew2,p.fe2)
    dur,q=pros_dur(o,ph)
    if fdur: dur=o['dur']
    fr=[];mac=[]
    for i in range(L):
        di=int(dur[i])
        if di==0: continue
        c=ph[i]*64+p.POSc[di]
        step=65536//di if di>1 else 65535
        r16=step//2
        dl=np.array([ (int(v)*step)>>16 for v in p.POSr]); st=c+(dl>>1)
        for off in range(di):
            e=min(off,di-1-off,8)
            fr.append(st+p.POSe[e]); st=st+dl
            b=p.BZ[r16>>8]; mac.append(sat8((int((b*q[i]).sum())+128)>>8)); r16=min(r16+step,65535)
    h=np.array(fr);chk('hs',h);T=len(h);mac=np.array(mac)
    hd=stack_i(norm(h)*32,4,8,p.ddw,p.fd,10,p.dw1,p.dw2,p.fd2)
    z=sat8(hd)@p.OUT+p.OUTB; chk('z',z)
    lm=sat8(z[:,:33]>>p.KL);pp=(z[:,33:66]>>p.KP)&255;ln=sat8(z[:,66:83]>>p.KN);fd=z[:,83]>>p.KF
    pad=np.concatenate([np.zeros(5,int),mac,np.zeros(5,int)]); acc=sum(p.SM[k]*pad[k:k+T] for k in range(11)); chk('sm',acc)
    f0=np.clip(((acc*p.SMF)>>14)+fd-64,-128,127)
    p.f0=f0
    if comp is None: comp=comp_table()
    buf=np.zeros(T*HOP+600,int);pos=0;seed=1;lv=[]
    for t in range(T):
        a=lm[t]-(f0[t]>>4); mx=max(a[1:].max(),ln[t].max()); lv.append(mx); off=int(comp[mx+128])-int(mx)
        iv=np.clip(a+off,0,255); iv[0]=0
        inn=np.clip(ln[t]+off,0,255)
        inn=np.stack([inn,np.append((inn[:-1]+inn[1:])>>1,0)],1).ravel()[:33]
        c=p.E[np.maximum(iv-p.LC[pp[t]],0)]*np.where((pp[t]+64)&128,-1,1); s=p.E[np.maximum(iv-p.LC[(pp[t]-64)&255],0)]*np.where(pp[t]&128,-1,1)
        s[32]=0; n=p.E[inn]
        X=np.zeros(64,complex); X[:33]=c+1j*(s+n); X[33:]=(c[1:32]+1j*(-s[1:32]+n[1:32]))[::-1]
        x=np.fft.ifft(X)*64; hv=rnd(x.real);hn=rnd(x.imag); chk('ir',np.r_[hv,hn])
        hv=np.roll(hv,8);hn=np.roll(hn,16)[:32]
        while pos<(HOP*2)<<8:
            i=t*HOP+(pos>>9); 
            if pos&256: g=np.append(hv,0)+np.append(0,hv); buf[i:i+65]+=g>>1
            else: buf[i:i+64]+=hv
            pos+=int(p.PER[f0[t]+128])
        pos-=(HOP*2)<<8
        for k in range(22):
            seed=(seed*5+0x3611)&0xffff; r=seed>>8
            i=t*HOP+k*4+(r&3); buf[i:i+32]+=hn if r&4 else -hn
    chk('buf',buf); buf=buf[:T*HOP]
    p.level=np.sqrt((buf[np.abs(buf)>1000]**2.).mean())
    e=0;out=np.empty(len(buf),int)
    for i,v in enumerate(buf):
        v=min(max(min(max(int(v)*gain,-32768),32767)+e+0x800,-32768),32767); q_=v>>12; e=((v&0xfff)-0x800); out[i]=q_+8
        if not shape: e=0
        elif shape=='half': e>>=1
    if dbg is not None: dbg.update(ph=ph,dur=dur,q=q,h=h,hd=hd,mac=mac,f0=f0,z=z,buf=buf,lv=np.array(lv))
    return buf,out
def save(fn,out): 
    from scipy.io import wavfile
    x=np.repeat(out-7.5,1)/8*.8; wavfile.write(fn,FS,(x*32767).astype(np.int16))
if __name__=='__main__':
    build(dump(SENT[0],'ref0.wav'));consts3()
    print('OUT max',abs(p.OUT).max(),'MACs',np.ceil(abs(p.OUT)/15).sum(),'nnz',(p.OUT!=0).sum(),'PH',abs(p.PH).max(),np.ceil(abs(p.PH)/15).sum(),'PR',abs(p.PR).max(),np.ceil(abs(p.PR)/15).sum(),'POSr',abs(p.POSr).max(),'per',p.PER.min(),p.PER.max(),'SMF',p.SMF)
    for i,s in enumerate(SENT):
        o=dump(s,f'ref{i}.wav');fs,ref=wavfile.read(f'ref{i}.wav');ref=resample_poly(ref/32768.,FS,24000)
        g={};lin=np.clip(255-(10-np.arange(-128,128)),0,255)
        b0,_=full(o,comp=lin,fdur=1); b,out=full(o,dbg=g,fdur=1); _,oh=full(o,shape='half',fdur=1);_,on=full(o,shape=False,fdur=1)
        f=o['f0']; T=min(len(f),len(g['f0']))
        r=[len(f),len(g['f0']),'dur diff',np.abs(g['dur']-o['dur']).max(),'lvmax',g['lv'].max(),np.percentile(g['lv'],50),'rms %.0f'%p.level]
        if len(f)==len(g['f0']): r.append('f0err %.3f'%np.abs(f-(g['f0']+64)/128).max())
        for nm,y in(('lin16',b0),('comp16',b),('4bit',(out-8)*4096),('half',(oh-8)*4096),('noshape',(on-8)*4096)): r.append(nm+' %.2f'%ed(ref,y[8:].astype(float))[0])
        r.append(np.bincount(out,minlength=16))
        print(*r); save(f'gb{i}.wav',full(o)[1])
    print(CHK)
