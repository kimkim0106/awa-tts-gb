"""重み → ROMの表と、展開済みの行列コード (RGBDS)。rom/gen.asm と rom/model.inc を書き出す"""
import re

import numpy as np

import model
from common import ROOT
from model import D, SMALL, WAVE, p, rnd

model.init()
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
# ROMバンクの割当 (256KB = バンク1〜15)。ページ番号を決め打ちする表は $4000 から、rt の空きに小物を入れる
PR=p.prior
B=dict(TAB=1,RT=1,FRONT=2,UI=2,VOC=3,RES=4,RN=7,DEC=9,OUT=10,PH=12,OBP=13 if p.coart else 12,CONV=9 if PR else 12,STDL=12 if p.coart else 13,COS=14,MIX=15)
P0=dict(DEC=0x40,OUT1=0x40,COS=0x40,RN=0x40)          # 決め打ちする表の先頭ページ
if SMALL: B=dict(TAB=6,RT=3,FRONT=6,UI=6,VOC=6,RES=3,RN=3,DEC=1,OUT=2,PH=2 if p.coart else 4,OBP=4,CONV=1 if PR else 4,STDL=5 if PR else 7,COS=5,MIX=6 if WAVE else 7); P0['OUT1']=0x40+len(p.PH8[0][0])
def sec(name,bank,align=None): w(f'SECTION "{name}",ROMX'+('[$4000]' if align==8 else '')+f',BANK[{bank}]'+(',ALIGN[8]' if align=='a' else ''))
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
    sec('dec8t',B['DEC'],8); pages(p.W18); pages(p.W28); a=0x40; b=0x40+len(p.W18)
    w(f'SECTION "dec8",ROMX,BANK[{B["DEC"]}]\nDecW1::')
    for i in range(D):
        if p.W18k[i].any(): w(f' ldh a,[hX+{i}]\n or a\n jp z,.s{i}\n{XN}'); macs8(p.W18k[i],'wAcc',a); w(f'.s{i}:')
    w(' ret\nDecW2::')
    for i in range(len(p.W28k)):
        if p.W28k[i].any(): w(f' ld a,[wAcc+{i}]\n dec a\n cp 127\n call c,.c{i}')   # 1..127 だけ
    w(' ret')
    for i in range(len(p.W28k)):
        if p.W28k[i].any(): w(f'.c{i}: inc a\n{XN}'); macs8(p.W28k[i],'wAcc2',b); w(' ret')
    # 足し戻し: 3つに分けて rt の空きに入れる
    cut=[0,(D+2)//3,(2*D+2)//3,D] if not SMALL else [0,D]
    for n in range(len(cut)-1):
        ds=range(cut[n],cut[n+1]); b0=0x40+2*D if not SMALL else 0x40+len(p.RN)+len(p.RTt); w(f'SECTION "res{n}t",ROMX[{b0*256}],BANK[{B["RES"]+n}]'); [lohi(None,raw(p.RS8[d])) for d in (ds if not SMALL else range(len(p.RS8)))]
        w(f'SECTION "res{n}",ROMX,BANK[{B["RES"]+n}]\nDecRes{n}::')
        for d in ds: w(f' ld a,[wAcc2+{d}]\n ld l,a\n ld h,{b0+2*(d-cut[n] if not SMALL else p.RSk[d])}\n ld a,[de]\n add [hl]\n ld [de],a\n inc h\n inc e\n ld a,[de]\n adc [hl]\n ld [de],a\n inc e')
        w(' ret')
    C0=0x40+(len(p.W18)+len(p.W28) if PR else 0)
    w(f'SECTION "conv8t",ROMX[{C0*256}],BANK[{B["CONV"]}]'); pages(p.C8); w(f'SECTION "conv8",ROMX,BANK[{B["CONV"]}]\nDecConv::')
    for d in range(D):
        ks=[(j,int(k)) for j,k in enumerate(p.C8k[d]) if k]; ks.sort(key=lambda t:t[1]<0)
        if not ks: w(f' xor a\n ldh [hX+{d}],a'); continue
        w(f' ld d,HIGH(wRing)+{d>>3}')
        for n,(j,k) in enumerate(ks):
            w(f' ldh a,[hTap+{j}]'+(f'\n or {(d&7)*32}' if d&7 else '')+f'\n ld e,a\n ld a,[de]\n ld l,a\n ld h,{C0+abs(k)-1}')
            if n==0: w(' ld c,[hl]' if k>0 else ' xor a\n sub [hl]\n ld c,a')
            else: w(f' ld a,c\n {"add" if k>0 else "sub"} [hl]\n ld c,a')
        w(f' ld a,c\n ldh [hX+{d}],a')
    w(' ret')
def out_banks():
    for b in (0,1):
        c,K=p.PH8[b]; OB=B['OUT']+(0 if SMALL else b); op=P0['OUT1'] if b else 0x40; w(f'SECTION "out{b}t",ROMX[{op*256}],BANK[{OB}]'); pages(c)
        w(f'SECTION "out{b}",ROMX,BANK[{OB}]')
        if b==0:
            by=lambda a:[int(x)>>s&255 for x in a for s in (0,8)]
            row=lambda k:by(p.OUTBP[k][:33]&65535)+[int(x) for x in p.PHBP[k]]+[0]*33+by(p.OUTBP[k][66:77]&65535)
            if p.coart: db('OutB::',by(p.OUTB[:33]&65535)+[0]*66+by(p.OUTB[66:77]&65535))
            elif not p.prior: db('OutB::',row(0))
        w(f'OutM{b+1}::')
        for i in range(D//2):
            w(f' ldh a,[hX+{D//2*b+i}]\n or a\n jp z,.s{i}\n{XN}'); macs(p.OUT[D//2*b+i],'wAcc'); macs8(K[i],'wAcc+66',op); w(f'.s{i}:')
        w(' ret')
def prior_bank():
    if not p.prior: return
    if p.coart:          # 音素ごとに 位相33, 声33, 雑音10。割合ごとの表で掛けて足す
        w(f'SECTION "mxt",ROMX,BANK[{B["OBP"]}],ALIGN[8]\nMxT::'); [lohi(None,raw(t)) for t in p.MX]
        w(f'SECTION "outpr",ROMX,BANK[{B["OBP"]}]\nPrPtr::\n dw '+','.join(f'PrRow+{76*k}' for k in range(56)))
        w('PrRow:'); [db(None,[*p.PHBP[k],*p.PR8[k][:33],*p.PR8[k][66:76]]) for k in range(56)]
        db('MixC::',p.MIXC*5); db('MixK::',model.MIX); return
    sec('outbp',B['OBP'],'a'); w('OutBP::'); w(' dw '+','.join(f'OutBR+{154*k}' for k in range(56)))
    row=lambda k:[int(x)>>s&255 for x in p.OUTBP[k][:33]&65535 for s in (0,8)]+[int(x) for x in p.PHBP[k]]+[0]*33+[int(x)>>s&255 for x in p.OUTBP[k][66:77]&65535 for s in (0,8)]
    w('OutBR:'); [db(None,row(k)) for k in range(56)]
def add_bank():
    """倍音を1本足すコード。BC=余弦表(段の表:位相) D=1サンプルの進み E=位相の下位 hCorr=8サンプル毎の補正"""
    sec('cost',B['COS'],8); [db(None,c) for c in p.COS]
    w(f'SECTION "addh",ROMX,BANK[{B["COS"]}]')
    if not WAVE: w('AddHarm::\n ld hl,wV')
    for b in range(7 if WAVE else 0,11):
        if b==7: w('AddHarm32::')      # 残り32サンプル分だけ
        w('\n'.join([' ld a,[bc]\n add [hl]\n ld [hl+],a\n ld a,c\n add d\n ld c,a']*8))
        if b<10: w(' ldh a,[hCorr]\n add e\n ld e,a\n ldh a,[hCorr+1]\n adc c\n ld c,a')
    w(' ret')
def noise_bank():
    m=B['MIX']
    if WAVE:
        sec('q4t',m,'a'); db('Q4T::',p.Q4); w(f'SECTION "wavtab",ROMX,BANK[{m}]'); db('NvT::',p.NV); db('Nr43T::',p.NR43)
    else:
        sec('nlt',m,8); [db(None,raw(l)) for l in p.NL]; db('TqT::',p.TQ)
        w(f'SECTION "nwave",ROMX,BANK[{m}]\nNwPtr::'); w(' dw '+','.join(f'NwDat+{608*i}' for i in range(len(p.NW))))
        w('NwDat:'); [db(None,np.concatenate([x,x[:96]])) for x in p.NW]
    w(f'DEF KN EQU {p.KN}\nDEF NLN EQU {p.NLN}\nDEF NK EQU {p.NK}\nDEF HFV EQU {model.HFV}\nDEF HFD EQU {model.HFD}\nEXPORT KN,NLN,NK,HFV,HFD')
def conv(name,Q,f,scale):
    w(name+'::')
    for d in range(D):
        if not Q[d].any(): w(f' xor a\n ldh [hX+{d}],a'); continue
        w(' ld hl,0')
        for j,q in enumerate(Q[d]):
            q=int(q)
            if q==0: continue
            assert abs(q)<=15
            w(f' ldh a,[hTap+{j}]'+(f'\n or {(d&7)*32}' if d&7 else '')+f'\n ld e,a\n ld d,HIGH(wRing)+{d>>3}\n ld a,[de]'+('\n cpl\n inc a' if q<0 else '')+f'\n ld c,a\n ld b,MULP+{2*(abs(q)-1)}\n ld a,[bc]\n add l\n ld l,a\n inc b\n ld a,[bc]\n adc h\n ld h,a')
        w(f' ld a,{f[d]}\n call {scale}\n ldh [hX+{d}],a')
    w(' ret')
# --- 乗算表 (バンク0)
w('SECTION "mul",ROM0[$2200]\nMulTab::')
for q in range(1,16): lohi(None,raw(np.arange(-128,128)*q))
w('SECTION "sqr",ROM0[$1E00]\nSqTab::'); f=np.arange(512)**2//4; db(None,f); db(None,f>>8)
w('SECTION "f2",ROM0'); 
db('EncF2',p.fe2)
w(' ALIGN 4\nSmQ::'); db(None,p.SM)
# --- 正規化と層ごとの倍率
sec('tab',B['TAB'],'a'); lohi('SqM::',raw(p.sq)); db('RnI::',p.RNI); sec('bz',B['TAB'],'a'); [db('BZ::' if c==0 else None,p.BZ[:,c]) for c in range(3)]
if not SMALL:
    for l in range(0,12,2): sec(f'rt{l}',B['RT']+l//2,8); [db(None,raw(p.rt[l+i])) for i in (0,1)]
else:      # 倍率の表 + 足し算。層ごとの専用コード。HL=リング BC=32
    q0=0x40+len(p.RN); w(f'SECTION "rtt",ROMX[{q0*256}],BANK[{B["RT"]}]'); [db(None,raw(t+128)) for t in p.RTt]
    w(f'SECTION "rtc",ROMX,BANK[{B["RT"]}]\nRtJump::\n dw '+','.join(f'Rt{l}' for l in range(12)))
    for l in range(12):
        w(f'Rt{l}:')
        for d in range(D):
            k,b=int(p.RTk[l,d]),int(p.RTb[l,d])
            if k<0: w(f' ld [hl],{b&255}\n add hl,bc'); continue
            w(f' ldh a,[hM+{d}]\n ld e,a\n ld d,{q0+k}\n ld a,[de]')
            if b>0: w(f' add {b}\n jr nc,.a{d}\n ld a,255\n.a{d}:')
            if b<0: w(f' sub {1-b}\n jr nc,.a{d}\n xor a\n.a{d}: inc a')
            w(' xor $80\n ld [hl],a\n add hl,bc')
        w(' ret')
w('SECTION "enc",ROM0'); conv('EncConv',p.edw,p.fe,'ScaleCt8'); matrix('EncW1',p.ew1,'wAcc','hX'); relu_matrix('EncW2',p.ew2,'wAcc2')
for b in range((len(p.RN)+62)//63): sec(f'rn{b}',B['RN']+b,8); [db(None,raw(x)) for x in p.RN[b*63:b*63+63]]
dec_banks(); out_banks(); add_bank(); noise_bank(); prior_bank()
sec('ph',B['PH']); matrix('PhM',p.PH,'wAcc','hX'); matrix('PrM',p.PR,'wAcc2','hX',list(range(D,D+16))); dw('Emb::',p.EMB)
dw('PhDB::',p.DB); db('DurT::',p.durt); w(f'DEF PHDB1 EQU {p.DB1&65535}\nDEF HOLDD EQU {model.HOLD[0]}\nDEF HOLDN EQU {model.HOLD[1]-1}\nEXPORT PHDB1,HOLDD,HOLDN')
sec('stdl',B['STDL']); dw('St0T::',p.ST0[:128])
dw('DlT::',p.DL[:128]); dw('StepT::',p.STEP[:128]); dw('PosE::',p.POSe)
sec('voct',B['VOC'],'a'); db('CompT::',255-p.comp); lohi('IncT::',raw(p.INC)); db('KofT::',raw(p.KOF)); lohi('WpT::',raw(p.WP)); db('NOfs::',p.NOFS); db('NMax::',p.NMAX)
# --- かな → 音素
cpp=open(f'{ROOT}/ref/awa_tts.cpp').read()
idn={k:int(v) for k,v in re.findall(r'(ID_\w+)\s*=\s*(\d+)',cpp)}
def arr(n):
    b=re.search(r'static const int8_t '+n+r'\[90\] = \{(.*?)\};',cpp,re.S)[1]; b=re.sub(r'//.*','',b)
    return [idn[t] if t in idn else int(t) for t in re.split(r'[,\s]+',b) if t]
K1,K2=arr('C1'),arr('C2'); assert len(K1)==len(K2)==90
ID=lambda s:idn['ID_'+s]; J=lambda c:ord(c)-0x30A1
combo={}
def add(h,s,a,b): combo[(J(h),J(s))]=(ID(a),ID(b))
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
sec('kana',B['FRONT']); db('KanaA::',K1);db('KanaB::',K2); db('Combo::',[x for (h,s),(a,b) in combo.items() for x in (h,s,a,b)]+[255])
d=np.arange(128); T64=lambda x:rnd(64*x)
db('ExpD4::',T64(np.exp(-d/4)));db('ExpD2::',T64(np.exp(-d/2)));db('ExpQ::',T64(.2+.8*np.exp(-d/5)))
def flags(id):
    vl={idn['ID_'+x] for x in 'K S T H P F SH CH TS KY HY PY FY TY KW'.split()}; fr={idn['ID_'+x] for x in 'S SH H F HY FY'.split()}
    asp={idn['ID_'+x] for x in 'S SH H F CH TS T K P HY KY PY TY'.split()}|set(range(13,18))
    br={1,2,3,5,6,7};maj={5,2,6,7};me=set(range(8,18))|{35,36}
    return (id in vl)|(id in fr)<<1|(id in asp)<<2|(id in br)<<3|(id in maj)<<4|(id in me)<<5|(8<=id<=12)<<6|(13<=id<=17)<<7
db('PhF::',[flags(i) for i in range(56)])
open(f'{ROOT}/rom/model.inc','w').write(f'DEF ND EQU {D}\nDEF EK EQU {p.edw.shape[1]}\nDEF PRIOR EQU {int(p.prior)}\nDEF COART EQU {int(p.coart)}\nDEF WAVE EQU {int(WAVE)}\nDEF ROT EQU {model.ROT}\nDEF FT EQU {model.FT}\nDEF SMALL EQU {int(SMALL)}\nDEF RNN EQU {len(p.RN)}\nDEF CSH EQU {p.CSH}\n'+''.join(f'DEF B_{k} EQU {v}\n' for k,v in B.items()))
open(f'{ROOT}/rom/gen.asm','w').write('INCLUDE "defs.inc"\n'+'\n'.join(out)+'\n')
