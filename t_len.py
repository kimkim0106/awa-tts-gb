# 上限長と空入力
import subprocess
from test import *
x=compare("きょうわいいてんきなので、こうえんまでさんぽにいってきました、たのしかった。",'cgb','len'); print(x if isinstance(x,str) else x[0])
