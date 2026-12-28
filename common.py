import subprocess,struct,numpy as np,os,tempfile
R=os.path.dirname(os.path.abspath(__file__))
INTS={'ids','pit','dur','cfg'}
MODEL=os.environ.get('MODEL','2kb')      # 2kb / 754b
MFILE={'2kb':'awa-voice-2kb.k2fn','754b':'awa-voice-754b.a5v2'}[MODEL]
def dump(text,wav=None):
    wav=wav or f'out/ref_{os.getpid()}.wav'; os.makedirs(R+'/out',exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        subprocess.run([R+'/ref/dump',R+'/ref/'+MFILE,text,R+'/'+wav],check=True,cwd=td)
        b=open(td+'/dump.bin','rb').read()
    at=0;o={}
    while at<len(b):
        l,=struct.unpack_from('<i',b,at);n=b[at+4:at+4+l].decode();at+=4+l
        c,=struct.unpack_from('<i',b,at);at+=4
        o[n]=np.frombuffer(b,'<i4' if n in INTS else '<f4',c,at).copy();at+=4*c
    D,eh,dh,ek,dk,ch,cn,nph,sep,pri=(int(x) for x in o['cfg'])
    if not sep:       # エンコーダとデコーダで重みを共有するモデル
        for a in ('e','d'): o[a+'dw'],o[a+'w1'],o[a+'w2']=o['dw'],o['w1'],o['w2']
        eh,ek=dh,dk
    for k,sh in dict(pros=(-1,16),h=(-1,D),hd=(-1,D),gb=(24,D),art=(56,24),in_proj=(40,D),edw=(D,ek),ew1=(D,eh),ew2=(eh,D),ddw=(D,dk),dw1=(D,dh),dw2=(dh,D),pos=(4,D),out_v=(D,ch),out_n=(D,cn),dur_w=(D,2),f0_h=(D,3),f0_lin=(16,3),dur_lin=(16,2)).items(): o[k]=o[k].reshape(sh)
    o['prior']=np.concatenate([o['alpha_prior'][0]*o['prior_h'].reshape(56,ch),o['alpha_prior'][1]*o['prior_n'].reshape(56,cn)],1) if pri else np.zeros((56,ch+cn),'f4')
    o['glottal_phase']=np.where(np.arange(16)<nph,o['glottal_phase'],0)
    return o
