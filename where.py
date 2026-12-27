import re,sys
S=sorted((int(b,16),int(a,16),n) for b,a,n in re.findall(r'^(\w+):(\w+) (\S+)$',open('awagb.sym').read(),re.M))
for x in sys.argv[1:]:
    b,a=(int(v,16) for v in x.split(':')); b=0 if a<0x4000 else b
    c=[s for s in S if s[0]==b and s[1]<=a]; print(x,c[-1][2],'+%x'%(a-c[-1][1]))
