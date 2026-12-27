# 8bit積和とFFTの桁あふれの余裕をランダムな文で確かめる (ct8,a8,r8は127、hdecは32767、irは16383が上限)
import sys,random
from gbm4 import *
init(); random.seed(int(sys.argv[1])); K='あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわんがぎぐげござじずぜぞだでどばびぶべぼぱぴぷぺぽ'; Y=['きゃ','しゅ','ちょ','にゃ','ひょ','りゅ','ぎょ','じゃ','ぴゃ','ふぁ','てぃ','っか','っち','っぱ','ー','ん']
CHK.clear(); nf=0
for n in range(45):
    s=''
    for _ in range(random.randint(1,30)):
        s+=random.choice(K) if random.random()<.75 else random.choice(Y)
        q=random.random(); s+="'" if q<.06 else '/' if q<.12 else '、' if q<.17 else ''
    s+=random.choice(['','。','?','!','、']); o=dump(s)
    ids=o['ids'];nf+=run(ids,rnd(o['pros']*64)).size//88
print('文45',nf,'コマ',{k:CHK[k] for k in('ct8','a8','r8','hdec','fft','ir','buf','z')})
