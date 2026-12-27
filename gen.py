# 重み → ROMテーブルと展開済み行列コード (RGBDS)
from gbm4 import *
import gbm4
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
def pages(c):
    """倍率ごとの8bit積の表 (添字は符号付きxの生バイト)"""
    for v in c: db(None,raw(rnd(np.arange(-128,128)*v)))
def macs8(col,acc,page):
    """8bitの積和。C=x E=-x。行の順と表の順の速い方で並べる"""
    it=[(int(r),int(k)) for r,k in enumerate(col) if k]; best=None
    for order in (it,sorted(it,key=lambda t:(t[1],t[0]))):
        t=[];cy=0;cur=None;bp=dp=None
        for n,(r,k) in enumerate(order):
            if cur is None: t.append(f' ld hl,{acc}+{r}');cy+=3
            elif cur!=r: t.append(f' ld l,LOW({acc}+{r})');cy+=2
            pg=page+abs(k)-1
            if k>0 and bp!=pg: t.append(f' ld b,{pg}');bp=pg;cy+=2
            if k<0 and dp!=pg: t.append(f' ld d,{pg}');dp=pg;cy+=2
            nxt=n+1<len(order) and order[n+1][0]==r+1
            t.append(f' ld a,[{"bc" if k>0 else "de"}]\n add [hl]\n ld [hl{"+" if nxt else ""}],a'); cy+=6; cur=r+1 if nxt else r
        if best is None or cy<best[0]: best=(cy,t)
    if best[1]: w('\n'.join(best[1]))
XN=' ld c,a\n cpl\n inc a\n ld e,a'
def dec_banks():
    sec('dec8t',9,8); pages(p.W18); pages(p.W28); a=0x40; b=0x40+len(p.W18)
    w('SECTION "dec8",ROMX,BANK[9]\nDecW1::')
    for i in range(22):
        if p.W18k[i].any(): w(f' ldh a,[hX+{i}]\n or a\n jp z,.s{i}\n{XN}'); macs8(p.W18k[i],'wAcc',a); w(f'.s{i}:')
    w(' ret\nDecW2::')
    for i in range(48):
        if p.W28k[i].any(): w(f' ld a,[wAcc+{i}]\n dec a\n cp 127\n call c,.c{i}')   # 1..127 だけ
    w(' ret')
    for i in range(48):
        if p.W28k[i].any(): w(f'.c{i}: inc a\n{XN}'); macs8(p.W28k[i],'wAcc2',b); w(' ret')
    sec('res8t',21,8); [lohi(None,raw(p.RS8[d])) for d in range(22)]
    w('SECTION "res8",ROMX,BANK[21]\nDecRes::')
    for d in range(22): w(f' ld a,[wAcc2+{d}]\n ld l,a\n ld h,{0x40+2*d}\n ld a,[de]\n add [hl]\n ld [de],a\n inc h\n inc e\n ld a,[de]\n adc [hl]\n ld [de],a\n inc e')
    w(' ret')
    sec('conv8t',23,8); pages(p.C8); w('SECTION "conv8",ROMX,BANK[23]\nDecConv::')
    for d in range(22):
        ks=[(j,int(k)) for j,k in enumerate(p.C8k[d]) if k]; ks.sort(key=lambda t:t[1]<0)
        if not ks: w(f' xor a\n ldh [hX+{d}],a'); continue
        w(f' ld d,HIGH(wRing)+{d>>3}')
        for n,(j,k) in enumerate(ks):
            w(f' ldh a,[hTap+{j}]'+(f'\n or {(d&7)*32}' if d&7 else '')+f'\n ld e,a\n ld a,[de]\n ld l,a\n ld h,{0x40+abs(k)-1}')
            if n==0: w(' ld c,[hl]' if k>0 else ' xor a\n sub [hl]\n ld c,a')
            else: w(f' ld a,c\n {"add" if k>0 else "sub"} [hl]\n ld c,a')
        w(f' ld a,c\n ldh [hX+{d}],a')
    w(' ret')
def out_banks():
    for b in (0,1):
        c,K=p.PH8[b]; sec(f'out{b}t',10+b,8); pages(c)
        w(f'SECTION "out{b}",ROMX,BANK[{10+b}]')
        if b==0:
            B=p.OUTB&65535; by=lambda a:[int(x)>>s&255 for x in a for s in (0,8)]
            db('OutB::',by(B[:33])+[int(x) for x in p.PHB]+[0]*33+by(B[66:84]))
        w(f'OutM{b+1}::')
        for i in range(11):
            w(f' ldh a,[hX+{11*b+i}]\n or a\n jp z,.s{i}\n{XN}'); macs(p.OUT[11*b+i],'wAcc'); macs8(K[i],'wAcc+66',0x40); w(f'.s{i}:')
        w(' ret')
def fft_banks():
    RE,IM=0xC5,0xC7
    def half(P,a,b): w(f' ld hl,{P*256+b}\n ld e,[hl]\n ld l,{a}\n ld a,[hl]\n sub e\n ld c,a\n inc h\n ld l,{b}\n ld d,[hl]\n ld l,{a}\n ld a,[hl]\n sbc d\n ld b,a\n dec h\n ld a,[hl]\n add e\n ld [hl],a\n inc h\n ld a,[hl]\n adc d\n ld [hl],a')
    def tm(k): w(f' ld h,{0x40+3*pg.index(k)}\n ld l,c\n ld a,[hl]\n inc h\n ld l,b\n add [hl]\n inc h\n ld e,a\n ld a,[hl]\n adc 0\n ld d,a')
    def put(P,b): w(f' ld hl,{(P+1)*256+b}\n ld [hl],a\n dec h\n ld [hl],e')          # A:E
    def bf(a,b,k):
        half(RE,a,b)
        if k==0: st=f' ld l,{b}\n ld [hl],b\n dec h\n ld [hl],c'; w(st); half(IM,a,b); w(st); return
        if k==16: w(' push bc'); half(IM,a,b); w(' xor a\n sub c\n ld e,a\n sbc a\n sub b'); put(RE,b); w(' pop de\n ld a,d'); put(IM,b); return
        rot=k>16; k&=15; tm(16-k); w(' push de'); tm(k); w(' push de'); half(IM,a,b)
        sb=' pop hl\n ld a,l\n sub e\n ld e,a\n ld a,h\n sbc d'; ad=' pop hl\n ld a,l\n add e\n ld e,a\n ld a,h\n adc d'
        tm(16-k); w(sb); put(IM if rot else RE,b); tm(k); w(ad)
        if rot: w(' ld d,a\n xor a\n sub e\n ld e,a\n sbc a\n sub d')
        put(RE if rot else IM,b)
    w('ASSERT wReL==$C500 && wReH==$C600 && wImL==$C700 && wImH==$C800')
    for n,(bank,lns,pg) in enumerate(((16,(64,),list(range(1,16))),(22,(32,16,8),list(range(2,16,2))),(24,(4,2),[]))):
        if pg:
            sec(f'fft{n}t',bank,8)
            for k in pg: db(None,p.TU[k]); lohi(None,raw(p.TS[k]))
        w(f'SECTION "fft{n}",ROMX,BANK[{bank}]\nFft{n}::')
        for ln in lns:
            for j in range(ln//2):
                for a in range(j,64,ln): bf(a,a+ln//2,j*(64//ln))
        w(' ret')
def conv(name,Q,f,scale):
    w(name+'::')
    for d in range(22):
        if not Q[d].any(): w(f' xor a\n ldh [hX+{d}],a'); continue
        w(' ld hl,0')
        for j,q in enumerate(Q[d]):
            q=int(q)
            if q==0: continue
            assert abs(q)<=15
            w(f' ldh a,[hTap+{j}]'+(f'\n or {(d&7)*32}' if d&7 else '')+f'\n ld e,a\n ld d,HIGH(wRing)+{d>>3}\n ld a,[de]'+('\n cpl\n inc a' if q<0 else '')+f'\n ld c,a\n ld b,MULP+{2*(abs(q)-1)}\n ld a,[bc]\n add l\n ld l,a\n inc b\n ld a,[bc]\n adc h\n ld h,a')
        w(f' ld a,{f[d]}\n call {scale}\n ldh [hX+{d}],a')
    w(' ret')
# --- bank0: 乗算表
w('SECTION "mul",ROM0[$2200]\nMulTab::')
for q in range(1,16): lohi(None,raw(np.arange(-128,128)*q))
w('SECTION "sqr",ROM0[$1E00]\nSqTab::'); f=np.arange(512)**2//4; db(None,f); db(None,f>>8)
w('SECTION "f2",ROM0'); 
db('EncF2',p.fe2)
w(' ALIGN 4\nSmQ::'); db(None,p.SM)
# --- 1: norm表
sec('tab',1,8); lohi('SqM::',raw(p.sq)); db('RnI::',p.RNI); w('SECTION "bz",ROMX,BANK[1],ALIGN[8]'); [db('BZ::' if c==0 else None,p.BZ[:,c]) for c in range(3)]
for l in range(0,12,2): sec(f'rt{l}',2+l//2,8); [db(None,raw(p.rt[l+i])) for i in (0,1)]
sec('enc',8); conv('EncConv',p.edw,p.fe,'ScaleCt8'); matrix('EncW1',p.ew1,'wAcc','hX'); relu_matrix('EncW2',p.ew2,'wAcc2')
for b in(0,1): sec(f'rn{b}',19+b,8); [db(None,raw(p.RN[b*63+i])) for i in range(63)]
dec_banks(); out_banks(); fft_banks()
sec('ph',12); matrix('PhM',p.PH,'wAcc','hX'); matrix('PrM',p.PR,'wAcc2','hX',list(range(22,38))); dw('Emb::',p.EMB)
dw('PhDB::',p.DB); db('DurT::',p.durt); w(f'DEF PHDB1 EQU {p.DB1&65535}\nDEF HOLDD EQU {gbm4.HOLD[0]}\nDEF HOLDN EQU {gbm4.HOLD[1]-1}\nEXPORT PHDB1,HOLDD,HOLDN')
sec('st0',13); dw('St0T::',p.ST0)
sec('dl',14); dw('DlT::',p.DL); dw('StepT::',p.STEP); dw('PosE::',p.POSe)
sec('voct',15,8); lohi('ExpT::',p.E); db('LcT::',p.LC); db('CompT::',p.comp); lohi('PerT::',raw(p.PER)); db('TqT::',raw(p.TQ))
db('BrH::',BR[(np.arange(64)-8)&63]); db('BrN::',BR[(np.arange(32)-16)&63])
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
