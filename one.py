import sys
from test import *
i=int(sys.argv[1]); x=compare(SENT[i] if i<len(SENT) else sys.argv[4],sys.argv[2],f's{i}',play=sys.argv[3]=='1'); print(i,sys.argv[2],x if isinstance(x,str) else x[0])
