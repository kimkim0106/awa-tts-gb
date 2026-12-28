import json,os
# 最終仕様: ROM と 1bit も違わないはずの参照モデル
import gbm3
from gbm3 import *
TMAX=736
def tw(k): return np.cos(np.pi*k/32)
def consts4():
    consts3(); o=p.o
    B,Ph,Bn,gl=basis(64)
    sv=np.array([3.]+[1.5/(1+.25*k) for k in range(1,p.nh)]); sn=np.array([2.5]+[1.2/(1+.28*k) for k in range(1,p.nn)]); mm=o['mcep_mean']
    Wl=(o['out_v']*sv)@B; Wp=(o['out_v']*sv)@Ph; Wn=((o['out_n']*sn)@Bn)[:,::2]
    bl=mm[:p.nh]@B; bp=mm[:p.nh]@Ph+gl; bn=(mm[p.nh:p.nh+p.nn]@Bn)[::2]+np.log(1.155/(1.03*np.sqrt(FS/200*3)/3))
    p.K=5
    f=2**p.K; rb=f/2
    p.OUT=rnd(np.concatenate([Wl*16,Wp*256/2/np.pi,Wn*16,o['f0_d'][:,None]*128],1)/R1*f)
    p.OUTB=rnd(np.concatenate([bl*16,np.angle(np.exp(1j*bp))*256/2/np.pi,bn*16,[o['f0_bias'][0]*128-64]])*f+rb)
    # 位相は 256で1周なので8bitの折り返しで足せる。前半と後半の列は別バンクなので代表値も別
    Wph=Wp*256/2/np.pi/R1; Wph=np.where(np.abs(Wph)*127<.5,0,Wph); p.PH8=[snap(Wph[:D//2],KNOB['ph']),snap(Wph[D//2:],KNOB['ph'])]; p.PHB=rnd(np.angle(np.exp(1j*bp))*256/2/np.pi)&255
    # 出力: 声の対数振幅33 / 位相33(8bit) / 雑音の形ごとの得点 NK / 雑音の平均 / f0微細
    p.C=C=np.array(json.load(open(os.path.dirname(os.path.abspath(__file__))+'/noise_shapes.json'))); p.NK=len(C)
    # 4〜12kHz の雑音の平均。サ行などはここに集まるので、出せる帯域に移して鳴らす
    fh=np.arange(4000,12001,125.); Bh=np.cos(np.arange(p.nn)[:,None]*np.log1p(fh/700)/np.log1p(12000/700)*np.pi).mean(1)
    hs=np.interp(np.arange(17),[0,6,9,12,14,16],[-4,-3,-1.2,.4,.9,.8]); hs-=.5*np.log(np.exp(2*hs).mean())
    Cc=C-C.mean(1,keepdims=True); SCS=12.
    p.OUT=rnd(np.concatenate([Wl*16,Wp*0,Wn@Cc.T*SCS,Wn.mean(1,keepdims=True)*16,(o['out_n']*sn)@Bh[:,None]*16,o['f0_d'][:,None]*128],1)/R1*f)
    p.OUTB=rnd(np.concatenate([bl*16,bp*0,(Cc@bn-(Cc**2).sum(1)/2)*SCS,[bn.mean()*16],[(mm[p.nh:p.nh+p.nn]@Bh+np.log(1.155/(1.03*np.sqrt(FS/200*3)/3)))*16],[o['f0_bias'][0]*128-64]])*f+rb)
    # 音素ごとの声の形の下地 (754Bモデル)。なければ全部同じ値
    pr=o['prior']; pv,pn=pr[:,:p.nh],pr[:,p.nh:]; p.prior=bool(pr.any())
    p.OUTBP=p.OUTB[None]+rnd(np.concatenate([pv@B*16,pv@Ph*0,(pn@Bn[:,::2])@Cc.T*SCS,(pn@Bn[:,::2]).mean(1,keepdims=True)*16,(pn@Bh[:,None])*16,np.zeros((56,1))],1)*f)
    p.PHBP=(rnd((np.angle(np.exp(1j*bp))+pv@Ph)*256/2/np.pi))&255
    C=np.concatenate([C,[hs]]); p.NMAX=rnd(C.max(1)*16); p.NOFS=rnd(-C.mean(1)*16)          # 形ごとの 最大値・平均→rms の補正 (1/16nat)
    p.AMAX=930
    F=np.arange(-128,128); per=2**(-(F+64)/128*np.log2(np.e))*FS/200    # 周期[サンプル]
    p.INC=rnd(65536/per)                                          # 1サンプルの位相の進み (65536=1周)
    # 倍音: 振幅 = 2*64*AMAX/周期/128 * e^((iv-255)/16) [8bit単位]。段 k は 1/8 nat 刻み、AT*e^(-k/8)
    p.AT=112.; CQ=KNOB['cos']; p.CSH=1 if CQ==8 else 2; p.KN=38*CQ//8
    p.KOF=np.maximum(rnd(-16*np.log(p.AMAX/per/p.AT)),0)            # k=(KOF[f0]+減衰)/2
    a=np.arange(256)*2*np.pi/256; p.COS=np.stack([rnd(p.AT*np.exp(-k/CQ)*np.cos(a)) for k in range(p.KN)])
    # 雑音: rms = AMAX*64*0.5/128 * e^((iv-255)/16)
    rng=np.random.default_rng(3); n=512; nw=[]
    for c in C:
        X=np.exp(np.interp(np.linspace(0,16,n//2+1),np.arange(17),c))*np.exp(2j*np.pi*rng.random(n//2+1)); X[0]=0; x=np.fft.irfft(X); nw.append(np.clip(rnd(x/np.sqrt((x**2).mean())*32),-127,127))
    nw[-1]=rnd(nw[-1]*.75); p.NW=np.array(nw); p.NLN=26; p.NT=1.
    r0=p.AMAX*64*.5/128                                             # iv=255 のときの rms
    p.NL=np.stack([np.clip(128+rnd(np.arange(-128,128)/32*r0*np.exp(-k/8-p.NT)),0,255) for k in range(p.NLN)])  # 段0 は iv=255-16NT
    x=(np.arange(512)-256)/128.; q=rnd(15*np.tanh(x*2.8)); p.q5=q; p.TQ=(((q+16)>>1)<<4)|((q+15)>>1)
    p.comp=comp_table(top=12,knee=6.5,exp_=2.5)
    st=np.array([0]+[65536//d if d>1 else 65535 for d in range(1,256)]); p.STEP=st
    p.DL=np.array([[(int(v)*int(s))>>16 for v in p.POSr] for s in st]); p.ST0=p.POSc+(p.DL>>1)
HOLD=(90,3)      # (0,1) なら毎コマ計算
def pick(hd,fid):
    """声の形を計算し直すコマを選ぶ。前に計算したコマとの差(L1)が HOLD[0] 以下なら最大 HOLD[1]-1 コマ使い回す"""
    src=np.zeros(len(hd),int);last=0
    for t in range(len(hd)):
        if t and t-last<HOLD[1] and (fid is None or fid[t]==fid[last]) and np.abs(hd[t]-hd[last]).sum()<=HOLD[0]: pass
        else: last=t
        src[t]=last
    return src
# ---- 波形メモリ版 (VOICE=wave): CH3 に声の1周期 32サンプル x 4bit、CH4 に雑音。1コマ32バイト
ROT=18          # 波形の開始位置(1/32周期)。差し替えの瞬間に音が途切れても目立たないよう、0付近から始める
FT=2816         # 1コマ = 88/8192秒 をタイマー(262144Hz)で数えた値
def wave_consts():
    F=np.arange(-128,128); per=2**(-(F+64)/128*np.log2(np.e))*FS/200
    p.WP=rnd(per*8)                                  # 2048-周波数レジスタ : f0=65536/WP
    x=(np.arange(256)-128)/128.; G=3.0; p.Q4=np.clip(rnd(7.5+7.5*np.tanh(x*G)),0,15)
    p.NR43=[0x60,0x60,0x50,0x70,0x70,0x60,0x43,0x60,0x40]   # 雑音の形ごとのCH4の速さ (4096〜32768Hz)
    r0=p.AMAX*64*.5/128; p.NV=np.clip(rnd(NGAIN*2*r0*np.exp(-np.arange(p.NLN)/8-p.NT)*G*7.5/128),0,15)
NGAIN=1.0
WAVE=os.environ.get('VOICE')=='wave'
class Wave:
    def __init__(s): s.acc=0; s.last=None; s.lw=None; s.out=[]; s.v=[]
    def frame(s,q_,jv,nk,ns,inc,kof,f0):
        v=np.full(32,128);st=0
        for m in range(1,16):
            st+=inc
            if st>=125*256: break
            b=(st+256)>>9; w=int(jv[b>>1]) if not b&1 else (int(jv[b>>1])+int(jv[(b>>1)+1]))>>1; k=(kof+w)>>p.CSH
            if k<p.KN: v=v+p.COS[k][(int(q_[(st+512)>>10])+(ROT+np.arange(32))*m*8)&255]
        v&=255; s.v.append(v); g=p.Q4[v]; wv=bytes((g[::2]<<4|g[1::2]).tolist())
        P=int(p.WP[f0+128]); n=0; dur=0; s.acc+=FT
        while True:                                   # 周期の切れ目で差し替わるように長さを決める
            s.acc-=4*P; dur+=4*P; n+=1
            if s.acc<2*P: break
        x=2048-P; nv=int(p.NV[nk]) if nk<p.NLN else 0; no=(nv<<4 if nv else 8, p.NR43[ns] if nv else 0)
        fl=(wv!=s.lw)|((no!=s.last)<<1); s.lw=wv; s.last=no
        s.out.append(wv+bytes([x&255,(x>>8)|(0x80 if fl&1 else 0),dur&255,dur>>8,no[0],no[1],fl]))
HFV,HFD=24,22     # 高域の雑音: 声より 24/16 nat 下までなら使う / 帯域内より 22/16 nat 以上強ければ専用の形にする
def run(ids,pros64,dbg=None,fdur=None):
    L=len(ids);d_={}
    x=p.EMB[ids]+pros64@p.PR; chk('x',x)
    ph=stack_i(norm(x)*32,0,4,p.edw,p.fe,8,p.ew1,p.ew2,p.fe2)
    z=np.concatenate([ph,pros64],1)@p.PH; chk('ph',z)
    d0=z[:,0]+p.DB[ids]; d0=np.clip(d0>>5,0,255); on=~np.isin(ids,[3,5,6,7])|(z[:,1]+p.DB1>0)
    dur=np.where(on,p.durt[d0],0); q=sat8((z[:,2:]+16)>>5)
    if fdur is not None: dur=fdur
    fr=[];mac=[];fid=[]
    for i in range(L):
        di=int(dur[i])
        if di==0: continue
        st=ph[i]*64+p.ST0[di]; r16=int(p.STEP[di])>>1
        for off in range(di):
            if len(fr)>=TMAX: break
            e=min(off,di-1-off,8); fr.append(st+p.POSe[e]); fid.append(ids[i]); st=st+p.DL[di]
            b=p.BZ[r16>>8]; s=sum(int(np.sign(q[i][c]))*(abs(int(q[i][c]))*int(b[c])) for c in range(3))
            mac.append(int(np.clip((s+128)>>8,-127,127))); r16=(r16+int(p.STEP[di]))&65535
    h=np.array(fr);chk('hs',h);T=len(h);mac=np.array(mac)
    hd=stack_i(norm(h)*32,4,8,p.ddw,p.fd,10,p.dw1,p.dw2,p.fd2)
    fid=np.array(fid); src=pick(hd,fid if p.prior else None); d_['src']=src
    z=hd@p.OUT+p.OUTBP[fid]; chk('z',z); zk=z>>p.K
    lm=np.clip(zk[:,:33],-112,112);pp=(mm8(hd[:,:D//2],*p.PH8[0])+mm8(hd[:,D//2:],*p.PH8[1])+p.PHBP[fid])&255
    N0=66;sc=z[:,N0:N0+p.NK];nm=zk[:,N0+p.NK];nh_=zk[:,N0+p.NK+1];fd=zk[:,N0+p.NK+2]
    fd=fd[src]; nm=np.clip(nm,-112,112); nh_=np.clip(nh_,-112,112)
    pad=np.concatenate([np.zeros(5,int),mac,np.zeros(5,int)]); acc=sum(p.SM[k]*pad[k:k+T] for k in range(11)); chk('sm',acc)
    f0=np.clip((((acc>>2)*15)>>8)+fd,-127,127)
    out=np.empty(T*HOP,int);th=0;seed=1;nh=[];W=Wave()
    for t in range(T):
        if src[t]==t:      # 新しく計算するコマ。使い回すコマは高さ(f0)だけ変える
            a=lm[t]-(f0[t]>>4); mv=int(a[1:].max()); q_=pp[t]
            ns=int(sc[t].argmax()); nl=int(nm[t])+int(p.NOFS[ns]); h_=int(nh_[t])
            if h_>nl and h_>max(mv-HFV,-128):
                if h_-nl>=HFD: ns=p.NK
                nl=h_
            mx=max(mv,min(nl+int(p.NMAX[ns]),127)); cm=int(p.comp[mx+128])
            jv=np.minimum(np.maximum(mx-a,0)+255-cm,255); nk=max(min(mx-nl+255-cm,255)-16,0)>>1     # 最大音量からの減衰 (1/16nat)
        inc=int(p.INC[f0[t]+128]); kof=int(p.KOF[f0[t]+128]); v=np.full(HOP,128); st=0; cnt=0
        for m in range(1,17):
            st+=inc
            if st>=125*256: break
            b=(st+256)>>9; w=int(jv[b>>1]) if not b&1 else (int(jv[b>>1])+int(jv[(b>>1)+1]))>>1
            k=(kof+w)>>p.CSH
            if k>=p.KN: continue
            ph0=(m*th+(int(q_[(st+512)>>10])<<8))&65535; s8=(st+128)>>8
            phase=((ph0+np.repeat(np.arange(11),8)*8*st)>>8)+np.tile(np.arange(8),11)*s8
            v=v+p.COS[k][phase&255]; cnt+=1
        W.frame(q_,jv,nk,ns,inc,kof,int(f0[t])); nh.append(cnt); chk('voice',v-128); v=v&255
        th=(th+HOP*inc)&65535
        seed=(seed*5+0x3611)&0xffff
        n=p.NL[nk][p.NW[ns][((seed>>7)+np.arange(HOP))&511]+128] if nk<p.NLN else 128
        out[t*HOP:(t+1)*HOP]=v+n
    d_['wave']=W.out; d_['wv']=np.array(W.v); d_['nh']=np.array(nh); ix=out; out=p.TQ[ix]; buf=(ix-256)*128
    d_.update(ph=ph,dur=dur,q=q,hs=h,hd=hd,mac=mac,f0=f0,z=z,buf=buf,out=out,q5=p.q5[ix],x=x)
    if dbg is not None: dbg.update(d_)
    return p.q5[ix]
def save5(fn,q): wavfile.write(fn,FS,(q/15*.85*32767).astype(np.int16))
def init():
    build(dump(SENT[0]));consts4();wave_consts()
if __name__=='__main__':
    init()
    print('OUT max',abs(p.OUT).max(),'MACs',np.ceil(abs(p.OUT)/15).sum(),'nnz',(p.OUT!=0).sum())
    for i,s in enumerate(SENT):
        o=dump(s,f'ref{i}.wav');fs,ref=wavfile.read(f'ref{i}.wav');rr=resample_poly(ref/32768.,FS,24000)
        g={}; q=run(o['ids'],rnd(o['pros']*64),g,fdur=o['dur']); print(len(o['dur']),o['dur'].sum(),'16bit %.2f 5bit %.2f'%(ed(rr,g['buf'].astype(float))[0],ed(rr,q[0:].astype(float)*1000)[0]),'倍音 %.1f rms5 %.1f clip %.3f'%(g['nh'].mean(),q[abs(q)>1].std(),(abs(q)==15).mean()))
        save5(f'gb{i}.wav',run(o['ids'],rnd(o['pros']*64)))
    print(CHK)
    a=[]
    for i in range(3):
        _,r=wavfile.read(f'ref{i}.wav');_,g=wavfile.read(f'gb{i}.wav'); a+=[r/32768.,np.zeros(9600),resample_poly(g/32768.,24000,FS)*.6,np.zeros(16000)]
    wavfile.write('compare.wav',24000,(np.clip(np.concatenate(a),-1,1)*32767).astype(np.int16))
