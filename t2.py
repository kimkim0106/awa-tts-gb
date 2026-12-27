from gbm2 import *
import gbm2
build(dump(SENT[0],'ref0.wav'));consts()
def env(x):
    # 5ms hop, 25ms, 調波を均した粗い帯域
    n=256;hop=40.96;w=np.hanning(n);F=int((len(x)-n)/hop)
    S=np.abs(np.fft.rfft(np.stack([x[int(i*hop):int(i*hop)+n]*w for i in range(F)]),axis=1))**2
    f=np.fft.rfftfreq(n,1/FS);c=np.array([350,600,850,1150,1500,1900,2300,2700,3100,3500,3850]);bw=np.array([200,200,220,250,300,320,320,320,320,320,300])
    return 10*np.log10(np.stack([S[:,abs(f-a)<b].mean(1) for a,b in zip(c,bw)],1)+1e-9)
def ed(a,b):
    A=env(a);B=env(b);n=min(len(A),len(B));i=np.linspace(0,len(A)-1,n).round().astype(int);j=np.linspace(0,len(B)-1,n).round().astype(int);A=A[i];B=B[j]
    act=A.max(1)>A.max()-35
    g=np.median((A-B)[act]);fl=A.max()-45;d=np.maximum(A,fl)-np.maximum(B+g,fl)
    return round(np.sqrt((d[act]**2).mean()),2),np.round(d[act].mean(0),1)
if __name__=='__main__':
  tot={}
  for i,s in enumerate(SENT):
    o=dump(s,f'ref{i}.wav');fs,ref=wavfile.read(f'ref{i}.wav');ref=resample_poly(ref/32768.,FS,24000)
    for N in (64,128):
      for fr in (1,2,8):
        y=synth_f(o['hd'],o['f0'],N,frac=fr)
        # 先頭の遅れ補正
        L=round(len(ref)*88/ (256*FS/24000)); PRE=N//8
        yy=y[PRE:PRE+L]
        e=ed(ref,yy);tot.setdefault((N,fr),[]).append(e)
  for k,v in tot.items(): print(k,'%.2f'%np.mean([x[0] for x in v]),np.mean([x[1] for x in v],0).round(1))
