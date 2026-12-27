import re,bisect
from test import *
S=sorted((int(b,16),int(a,16),n) for b,a,n in re.findall(r'^(\w+):(\w+) (\S+)$',open('awagb.sym').read(),re.M))
def go(text):
    log,r=rom(text,'dmg','p',extra='prof\n'); T=int.from_bytes(r['t'].tobytes(),'little'); tot={}
    for l in open('out/prof.txt'):
        b,a,c=l.split(); i=bisect.bisect_right(S,(int(b,16),int(a,16),'~'))-1; n=S[i][2].split('.')[0]; tot[n]=tot.get(n,0)+float(c)/8
    print(T,re.findall(r'ok ([\d.]+) s',log),'M-cycles/frame'); 
    for n,c in sorted(tot.items(),key=lambda x:-x[1])[:24]: print(f'{n:12s}{c/T:9.0f}')
go('はじめまして。')
