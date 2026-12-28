# 画面の文字: utf8_text の gen_font.py (+bdf2gb) で、使う字だけ美咲ゴシック第2からタイル化
import os,re,subprocess,sys
R=os.path.dirname(os.path.abspath(__file__))
UT=os.environ.get('UTF8_TEXT',f'{R}/../utf8_text')
A='ぁあぃいぅうぇえぉおかがきぎくぐけげこごさざしじすずせぜそぞただちぢっつづてでとどなにぬねのはばぱひびぴふぶぷへべぺほぼぽまみむめもゃやゅゆょよらりるれろゎわゐゑをんゔヵヶヷヸヹヺ'
ALL=A+'ー’／、。？！'; assert len(ALL)==97
code={c:i for i,c in enumerate(ALL)}
SUB={'ゔ':'ヴ','ヷ':'　','ヸ':'　','ヹ':'　','ヺ':'　'}   # 美咲に無い字
MSG=[('MsgEdit',['START:よむ　B:けす','SELECT:゛゜小／、。？！']),('MsgSyn',['ごうせい中　B:やめる','']),
     ('MsgPlay',['さいせい中　B:とめる','']),('MsgCut',['さいせい中　B:とめる','ながいので　とちゅうまで']),
     ('MsgRam',['カートリッジのRAMが','たりません　32KBいります']),('MsgErr',['もじを　いれてね',''])]
BAR='▏▎▍▌▋▊▉█'; CUR='→'
use=''.join(SUB.get(c,c) for c in ALL)+BAR+CUR+''.join(''.join(l) for _,l in MSG)
open(f'{R}/rom/strings.h','w').write('static const char *const strings="'+use+'";\n')
r=subprocess.run([sys.executable,f'{UT}/tools/gen_font.py','--bdf',f'{R}/font/misaki_gothic_2nd.bdf','--src',f'{R}/rom/strings.h','--out',f'{R}/rom/font'],capture_output=True,text=True)
if r.returncode: sys.exit(r.stdout+r.stderr)
src=open(f'{R}/rom/font.c').read(); a,b=src.split('font_tiles_map[]')
data=[int(x,16) for x in re.findall(r'0x([0-9A-F]{2})\b',re.sub(r'/\*.*?\*/','',a))]
fm={int(c,16):int(i)+1 for c,i in re.findall(r'\{ 0x([0-9A-F]+), (\d+) \}',b)}   # タイル0は空白
assert len(data)==len(fm)*8 and len(fm)<256
def tile(c):
    if c in ' 　': return 0
    o=ord(c); return fm[o-0x21+0xFF01 if 0x21<=o<=0x7e else o]
o=['INCLUDE "defs.inc"','SECTION "gfx",ROMX,BANK[B_UI]']
def db(n,a):
    o.append(n+'::'); o.extend(' db '+','.join(map(str,a[i:i+16])) for i in range(0,len(a),16))
o.append(f'DEF FONTN EQU {len(fm)}\nDEF TCUR EQU {tile(CUR)}\nEXPORT FONTN,TCUR')
db('Font',data); db('TokTile',[tile(SUB.get(c,c)) for c in ALL]); db('BarTile',[tile(c) for c in BAR])
for n,ls in MSG:
    assert all(len(l)<=20 for l in ls),n
    db(n,[tile(c) for l in ls for c in l.ljust(20)])
grid=['あかさたなはまやらわ','いきしちにひみゆりを','うくすつぬふむよるん','えけせてねへめ’れー','おこそとのほも／ろ、']
db('Grid',[code[c] for r in grid for c in r])
m=list(range(97))
def cyc(s):
    for a,b in zip(s,s[1:]+s[0]): m[code[a]]=code[b]
for s in ['かが','きぎ','くぐ','けげ','こご','さざ','しじ','すず','せぜ','そぞ','ただ','ちぢ','つっづ','てで','とど','はばぱ','ひびぴ','ふぶぷ','へべぺ','ほぼぽ','あぁ','いぃ','うぅゔ','えぇ','おぉ','やゃ','ゆゅ','よょ','わゎ','、。？！']: cyc(s)
db('ModT',m)
db('InitText',[code[c] for c in 'こんにちわ、げーむぼーいです。']+[255])
open(f'{R}/rom/gfx.asm','w').write('\n'.join(o)+'\n')
print('font',len(fm),'tiles',len(data),'bytes')
