# ROM をエミュレータで動かし、参照モデルと1バイト単位で比べる
import sys,subprocess,re,os
import gbm4
from gen import *   # init 済み p, tokens
ROM={'2kb':'awagb','754b':'awagb754'}[MODEL]+('w' if gbm4.WAVE else '')+('s' if SMALL else '')
sym={}
for l in open(ROM+'.sym'):
    m=re.match(r'(\w+):(\w+) (\S+)$',l); 
    if m: sym[m[3]]=int(m[2],16)
import gbm4
CART=int(os.environ.get('SB_RAM','131072'))      # カートリッジRAMの容量を変えて試す (0 も可)
def layout(model):
    n=CART//4096; w=0 if n>=16 or model=='dmg' else 6; k=n+w
    gbm4.TMAX=next(T for b,T in(((16,940),(14,812),(8,428),(6,300)) if gbm4.WAVE else ((16,736),(14,651),(8,371),(6,279))) if k>=b); return w
BD='/Applications/SameBoy.app/Contents/Resources'
def rom(text,model='cgb',tag='t',maxs=400,play=False,extra=''):
    wr=layout(model)
    tk=tokens(text); S=sym; f=lambda n:f'out/{tag}_{n}'
    os.makedirs('out',exist_ok=True)
    c='ms 6000\n'+''.join(f'poke {S["wText"]+i:x} {t}\n' for i,t in enumerate(tk))+f'poke {S["wTextLen"]:x} {len(tk)}\npoke {S["wDirty"]:x} 1\n'
    c+=f'key 7 1\nms 60\nkey 7 0\nuntil {S["wState"]:x} 1 5\nuntil {S["wState"]:x} 2 {maxs}\npc\n'
    if play: c+=f'audio {f("audio")}\nuntil {S["wState"]:x} 0 30\naudio off\n'
    c+=f'dump 0 {S["wIds"]:x} 128 {f("ids")}\ndump 0 {S["wPit"]:x} 128 {f("pit")}\ndump 0 {S["wFv"]:x} 2048 {f("fv")}\ndump 0 {S["wMac"]:x} 768 {f("mac")}\ndump 0 {S["wPcmT"]:x} 2 {f("t")}\ndump 0 ff80 126 {f("hram")}\nraw 0 {f("cart")}\nraw 1 {f("wram")}\n'+extra
    r=subprocess.run(['./sbrun',ROM+'.gb',model,BD],input=c,capture_output=True,text=True)
    if 'CRASH' in r.stdout: return r.stdout,None
    g=lambda n,t='u1':np.fromfile(f(n),t)
    d={n:g(n) for n in('ids','pit','fv','mac','t','hram')}; d['pcm']=np.concatenate([g('cart')[:CART],g('wram')[8192:8192+4096*wr]]); return r.stdout,d
def compare(text,model='cgb',tag='t',**k):
    layout(model); o=dump(text); d={}; run(o['ids'],rnd(o['pros']*64),d)
    log,r=rom(text,model,tag,**k)
    if r is None: return log
    L=len(o['ids']);T=len(d['f0']); res=[]
    if 'TIMEOUT' in log: return log
    fv=r['fv'].view('i1').reshape(128,16)[:L]
    res.append(f"L={L} T={T}/{int.from_bytes(r['t'].tobytes(),'little')}")
    for n,a,b in (('ids',r['ids'][:L],o['ids']),('pit',r['pit'][:L],o['pit']),('fv',fv,rnd(o['pros']*64)),('pcm',r['pcm'][:T*32].reshape(-1,32)[:,:23],np.array([list(x) for x in d['wave']])) if gbm4.WAVE else ('pcm',r['pcm'][:T*88],d['out'])):
        a=a.astype(int);b=np.asarray(b).astype(int)
        res.append(n+(':OK' if (a==b).all() else f':NG {(a!=b).sum()}/{a.size} 最初 {np.argwhere(a!=b)[0]}'))
    return ' '.join(res)+' | '+' '.join(re.findall(r'ok ([\d.]+) s',log))+(' '+log if 'TIMEOUT' in log else ''),r,d,o
if __name__=='__main__':
    x=compare(SENT[0]); 
    print(x if isinstance(x,str) else x[0])
    if not isinstance(x,str): r,d,o=x[1:]; print(r['ids'][:40],o['ids'],sep='\n')
