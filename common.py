import subprocess,struct,numpy as np,os,tempfile
R=os.path.dirname(os.path.abspath(__file__))
INTS={'ids','pit','dur'}
def dump(text,wav=None):
    wav=wav or f'out/ref_{os.getpid()}.wav'; os.makedirs(R+'/out',exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        subprocess.run([R+'/ref/dump',R+'/ref/awa-voice-2kb.k2fn',text,R+'/'+wav],check=True,cwd=td)
        b=open(td+'/dump.bin','rb').read()
    at=0;o={}
    while at<len(b):
        l,=struct.unpack_from('<i',b,at);n=b[at+4:at+4+l].decode();at+=4+l
        c,=struct.unpack_from('<i',b,at);at+=4
        o[n]=np.frombuffer(b,'<i4' if n in INTS else '<f4',c,at).copy();at+=4*c
    for k,sh in dict(pros=(-1,16),h=(-1,22),hd=(-1,22),gb=(24,22),art=(56,24),in_proj=(40,22),edw=(22,5),ew1=(22,28),ew2=(28,22),ddw=(22,7),dw1=(22,48),dw2=(48,22),pos=(4,22),out_v=(22,24),out_n=(22,12),dur_w=(22,2),f0_h=(22,3),f0_lin=(16,3),dur_lin=(16,2)).items(): o[k]=o[k].reshape(sh)
    return o
