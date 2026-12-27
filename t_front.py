import random,subprocess
from test import *
random.seed(int(sys.argv[1])); S=sym; f=f'out/fr{sys.argv[1]}'
W=['きょう','わ','いい','てんき','です','がっこう','しゃしん','ふぁいる','くすり','すし','ひと','つき','ちかてつ','らーめん','こーひー','ぴかちゅう','うぃんどう','ゔぁいおりん','ぱーてぃー','じゅぎょう','ました','きって','ほん','んー','でゅえっと','あした','ふくしき','すすきの','しつもん','くゎ','とぅ','きき','ひゃく']
T=[]
for _ in range(40):
    s=''
    while len(s)<random.randint(3,24):
        w_=random.choice(W); 
        if random.random()<.4: k=random.randint(1,len(w_)); w_=w_[:k]+("'" if k==len(w_) or w_[k] not in 'ゃゅょぁぃぅぇぉゎ' else '')+w_[k:]
        s+=w_+random.choice(['','','','/','、','。','？','！'])
    T.append((s[:30]).replace('？','?').replace('！','!'))
c='ms 6000\n'
for i,t in enumerate(T):
    tk=tokens(t); c+=''.join(f'poke {S["wText"]+j:x} {v}\n' for j,v in enumerate(tk))+f'poke {S["wTextLen"]:x} {len(tk)}\npoke {S["wDirty"]:x} 1\nkey 7 1\nms 60\nkey 7 0\nms 300\ndump 0 {S["wIds"]:x} 512 {f}_{i}i\ndump 0 {S["wFv"]:x} 2048 {f}_{i}f\nkey 5 1\nuntil {S["wState"]:x} 0 30\nkey 5 0\nms 100\n'
r=subprocess.run(['./sbrun','awagb.gb','cgb',BD],input=c,capture_output=True,text=True); bad=0
if 'CRASH' in r.stdout or 'TIMEOUT' in r.stdout: print(r.stdout[-400:])
for i,t in enumerate(T):
    o=dump(t);L=len(o['ids']);a=np.fromfile(f'{f}_{i}i','u1');v=np.fromfile(f'{f}_{i}f','i1').reshape(128,16)[:L]
    e=[n for n,ok in(('ids',(a[:L]==o['ids']).all()),('pit',(a[256:256+L]==o['pit']).all()),('fv',(v==rnd(o['pros']*64)).all())) if not ok]
    if e: bad+=1; print(t,e,a[:L],o['ids']) if bad<4 else 0
print(sys.argv[1],'前処理',len(T)-bad,'/',len(T))
CHK.clear()
for t in T[:14]:
    o=dump(t); run(o['ids'],rnd(o['pros']*64))
print({k:v for k,v in CHK.items() if k in('hdec','cacc','a1','a2','fft','ir','buf','z','hs','sm')})
