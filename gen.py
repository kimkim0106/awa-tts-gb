# 重み → ROMテーブルと展開済み行列コード (RGBDS)
from gbm4 import *
init()
out=[]
def w(s): out.append(s)
raw=lambda t:np.roll(np.asarray(t),-128,axis=-1)     # 符号付き index(-128..127) を生バイト順に
def db(name,a):
    a=np.asarray(a).ravel()&255
    if name: w(name.rstrip(':')+'::')
    for i in range(0,len(a),16): w(' db '+','.join(map(str,a[i:i+16])))
def dw(name,a):
    a=np.asarray(a).ravel()&65535
    if name: w(name.rstrip(':')+'::')
    for i in range(0,len(a),16): w(' dw '+','.join(map(str,a[i:i+16])))
def lohi(name,a): db(name,a); db(None,np.asarray(a)>>8)
def sec(name,bank,align=None): w(f'SECTION "{name}",ROMX'+('[$4000]' if align else '')+f',BANK[{bank}]')
def macs(col,acc):
    """HL を acc に沿って進めながら積を足す。C=x E=-x"""
    cur=None
    for r,q in enumerate(col):
        q=int(q);
        if q==0: continue
        while q:
            m=min(abs(q),15); s=1 if q>0 else -1
            a=r*2
            if cur is None: w(f' ld hl,{acc}+{a}')
            elif cur!=a: w(f' ld l,LOW({acc}+{a})')
            R,X=('b','bc') if s>0 else ('d','de')
            w(f' ld {R},MULP+{2*(m-1)}'); w(f' ld a,[{X}]\n add [hl]\n ld [hl+],a\n inc {R}\n ld a,[{X}]\n adc [hl]\n ld [hl+],a')
            cur=a+2; q-=s*m
def matrix(name,W,acc,src,xs=None):
    w(name+'::')
    for d in range(W.shape[0]):
        if not W[d].any(): continue
        w(f' ldh a,[{src}+{d if xs is None else xs[d]}]\n or a\n jp z,.s{d}\n ld c,a\n cpl\n inc a\n ld e,a'); macs(W[d],acc); w(f'.s{d}:')
    w(' ret')
def relu_matrix(name,W,acc):
    w(name+'::')
    for j in range(W.shape[0]):
        if W[j].any(): w(f' ld a,[wA+{j}]\n or a\n call nz,.c{j}')
    w(' ret')
    for j in range(W.shape[0]):
        if not W[j].any(): continue
        w(f'.c{j}: bit 7,a\n jr z,.g{j}\n sub 127\n call .g{j}\n ld a,127\n.g{j}: ld c,a\n cpl\n inc a\n ld e,a'); macs(W[j],acc); w(' ret')
def relu_fast(name,W,acc):
    w(name+'::')
    for j in range(W.shape[0]):
        if W[j].any(): w(f' ld hl,wAcc+{2*j+1}\n bit 7,[hl]\n call z,.c{j}')
    w(' ret')
    for j in range(W.shape[0]):
        if not W[j].any(): continue
        w(f'.c{j}: call ReluJ\n ret z\n bit 7,a\n jr z,.g{j}\n sub 127\n call .g{j}\n ld a,127\n.g{j}: ld c,a\n cpl\n inc a\n ld e,a'); macs(W[j],acc); w(' ret')
def conv(name,Q,f,scale,fast=None):
    w(name+'::')
    for d in range(22):
        if not Q[d].any(): w(f' xor a\n ldh [hX+{d}],a'); continue
        w(' ld hl,0')
        for j,q in enumerate(Q[d]):
            q=int(q)
            if q==0: continue
            assert abs(q)<=15
            w(f' ldh a,[hTap+{j}]'+(f'\n or {(d&7)*32}' if d&7 else '')+f'\n ld e,a\n ld d,HIGH(wRing)+{d>>3}\n ld a,[de]'+('\n cpl\n inc a' if q<0 else '')+f'\n ld c,a\n ld b,MULP+{2*(abs(q)-1)}\n ld a,[bc]\n add l\n ld l,a\n inc b\n ld a,[bc]\n adc h\n ld h,a')
        if fast is None: w(f' ld a,{f[d]}\n call {scale}\n ldh [hX+{d}],a'); continue
        R=int((abs(Q[d]).sum()*127>>8)+1); off=len(fast); fast.extend(int(v) for v in p.CTH[d][128-R:128+R]); assert abs(p.CTH[d][128-R:128+R]).max()+p.CTL[d].max()<32768
        # HL=acc -> TH[h]+TL[l]
        w(f' ld e,l\n ld a,h\n add a\n ld c,a\n sbc a\n ld b,a\n ld hl,CtH+{(off+R)*2}\n add hl,bc\n ld a,[hl+]\n ld b,[hl]\n ld h,HIGH(CtL)+{2*d}\n ld l,e\n add [hl]\n ld c,a\n inc h\n ld a,[hl]\n adc b\n ld h,a\n ld l,c\n call Sat7\n ldh [hX+{d}],a')
    w(' ret')
# --- bank0: 乗算表
w('SECTION "mul",ROM0[$2200]\nMulTab::')
for q in range(1,16): lohi(None,raw(np.arange(-128,128)*q))
w('SECTION "sqr",ROM0[$1E00]\nSqTab::'); f=np.arange(512)**2//4; db(None,f); db(None,f>>8)
w('SECTION "f2",ROM0'); 
for n,a in(('EncF2',p.fe2),('DecF2',p.fd2)): db(n+':',a)
w(' ALIGN 4\nSmQ::'); db(None,p.SM)
# --- 1: norm表
sec('tab',1,8); lohi('SqM::',raw(p.sq)); db('RnI::',p.RNI); w('SECTION "bz",ROMX,BANK[1],ALIGN[8]'); [db('BZ::' if c==0 else None,p.BZ[:,c]) for c in range(3)]
for l in range(0,12,2): sec(f'rt{l}',2+l//2,8); [db(None,raw(p.rt[l+i])) for i in (0,1)]
sec('enc',8); conv('EncConv',p.edw,p.fe,'ScaleCt8'); matrix('EncW1',p.ew1,'wAcc','hX'); relu_matrix('EncW2',p.ew2,'wAcc2')
sec('dec',9); matrix('DecW1',p.dw1,'wAcc','hX'); relu_fast('DecW2',p.dw2,'wAcc2')
sec('ctl',23,8); w('CtL::'); [lohi(None,p.CTL[d]) for d in range(22)]
cth=[]; w('SECTION "decconv",ROMX,BANK[23]'); conv('DecConv',p.ddw,p.fd,'',cth); dw('CtH::',cth)
for b in(0,1): sec(f'rn{b}',19+b,8); [db(None,raw(p.RN[b*63+i])) for i in range(63)]
for b in(0,1):
    sec(f'rst{b}',21+b,8); [(lohi(None,p.RSL[d]),lohi(None,raw(p.RSH[d]))) for d in range(11*b,11*b+11)]
    w(f'SECTION "rsc{b}",ROMX,BANK[{21+b}]\nRes{b}::')
    for d in range(11*b,11*b+11):
        w(f' ld a,[wAcc2+{2*d}]\n ld l,a\n ld h,{0x40+4*(d-11*b)}\n ld c,[hl]\n inc h\n ld b,[hl]\n ld a,[wAcc2+{2*d+1}]\n ld l,a\n inc h\n ld a,[hl]\n add c\n ld c,a\n inc h\n ld a,[hl]\n adc b\n ld b,a\n ld a,[de]\n add c\n ld [de],a\n inc e\n ld a,[de]\n adc b\n ld [de],a\n inc e')
    w(' ret')
sec('out1',10); dw('OutB::',p.OUTB); matrix('OutM1',p.OUT[:11],'wAcc','hX',list(range(11)))
sec('out2',11); matrix('OutM2',p.OUT[11:],'wAcc','hX',list(range(11,22)))
sec('ph',12); matrix('PhM',p.PH,'wAcc','hX'); matrix('PrM',p.PR,'wAcc2','hX',list(range(22,38))); dw('Emb::',p.EMB)
dw('PhDB::',p.DB); db('DurT::',p.durt); w(f'DEF PHDB1 EQU {p.DB1&65535}\nEXPORT PHDB1')
sec('st0',13); dw('St0T::',p.ST0)
sec('dl',14); dw('DlT::',p.DL); dw('StepT::',p.STEP); dw('PosE::',p.POSe)
sec('voct',15,8); lohi('ExpT::',p.E); db('LcT::',p.LC); db('CompT::',p.comp); lohi('PerT::',raw(p.PER)); db('TqT::',raw(p.TQ))
db('BrH::',BR[(np.arange(64)-8)&63]); db('BrN::',BR[(np.arange(32)-16)&63])
sec('fftt',16,8); w('TwT::')
for k in range(1,16): db(None,p.TU[k]); lohi(None,raw(p.TS[k]))
# --- 17: かな
cpp=open('ref/awa_tts.cpp').read(); import re
idn={k:int(v) for k,v in re.findall(r'(ID_\w+)\s*=\s*(\d+)',cpp)}
def arr(n):
    b=re.search(r'static const int8_t '+n+r'\[90\] = \{(.*?)\};',cpp,re.S)[1]; b=re.sub(r'//.*','',b)
    return [idn[t] if t in idn else int(t) for t in re.split(r'[,\s]+',b) if t]
K1,K2=arr('C1'),arr('C2'); assert len(K1)==len(K2)==90
ID=lambda s:idn['ID_'+s]; J=lambda c:ord(c)-0x30A1
combo={}
def add(h,s,a,b): combo[(J(h),J(s))]=(ID(a),ID(b))
for h,s_,v in [('ア','ァ',0)][:0]: pass
Yo=dict(zip('ャュョェ','AUOE')); V5=dict(zip('ァィゥェォ','AIUEO'))
for h,t in zip('キギシジチヂニヒビピミリ',['KY','GY','SH','J','CH','J','NY','HY','BY','PY','MY','RY']):
    for s,v in Yo.items(): add(h,s,t,v)
for s,v in V5.items():
    if v!='U':
        for h,t in(('フ','F'),('ヴ','V'),('ツ','TS')): add(h,s,t,v)
    if v in 'IEO': add('ウ',s,'W',v)
    for h,t in(('ク','KW'),('グ','GW')): add(h,s,t,v)
for h,t in(('ク','KW'),('グ','GW')): add(h,'ヮ',t,'A')
for s in 'ャュョ':
    for h,t in(('フ','FY'),('テ','TY'),('デ','DY')): add(h,s,t,Yo[s])
add('テ','ィ','T','I');add('デ','ィ','D','I');add('ト','ゥ','T','U');add('ド','ゥ','D','U');add('ス','ィ','S','I');add('ズ','ィ','Z','I');add('イ','ェ','Y','E')
sec('kana',17); db('KanaA::',K1);db('KanaB::',K2); db('Combo::',[x for (h,s),(a,b) in combo.items() for x in (h,s,a,b)]+[255])
d=np.arange(128); T64=lambda x:rnd(64*x)
db('ExpD4::',T64(np.exp(-d/4)));db('ExpD2::',T64(np.exp(-d/2)));db('ExpQ::',T64(.2+.8*np.exp(-d/5)))
SPEC='ァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂッツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマミムメモャヤュユョヨラリルレロヮワヰヱヲンヴヵヶヷヸヹヺ'
EXTRA={'ー':90,"'":91,'/':92,'、':93,'。':94,'?':95,'!':96}
def tokens(t):
    r=[]
    for c in t:
        o_=ord(c)
        if 0x3041<=o_<=0x3096: c=chr(o_+0x60)
        r.append(EXTRA[c] if c in EXTRA else ord(c)-0x30A1)
    return r
def flags(id):
    vl={idn['ID_'+x] for x in 'K S T H P F SH CH TS KY HY PY FY TY KW'.split()}; fr={idn['ID_'+x] for x in 'S SH H F HY FY'.split()}
    asp={idn['ID_'+x] for x in 'S SH H F CH TS T K P HY KY PY TY'.split()}|set(range(13,18))
    br={1,2,3,5,6,7};maj={5,2,6,7};me=set(range(8,18))|{35,36}
    return (id in vl)|(id in fr)<<1|(id in asp)<<2|(id in br)<<3|(id in maj)<<4|(id in me)<<5|(8<=id<=12)<<6|(13<=id<=17)<<7
db('PhF::',[flags(i) for i in range(56)])
if __name__=='__main__':
    open('rom/gen.asm','w').write('INCLUDE "defs.inc"\n'+'\n'.join(out)+'\n'); print(len(out),'lines',len(combo),'combos')
