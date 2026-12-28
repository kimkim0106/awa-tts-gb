"""どの処理に時間がかかっているか。1コマあたりのサイクル数を多い順に"""
import bisect
import collections

import rom

_, m, _ = rom.synthesize('はじめまして。', 'dmg', profile=True)
names = sorted((b, a, n) for n, (b, a) in rom.SYM.items())
total = collections.Counter()
for line in m['prof'].splitlines():
    bank, at, clocks = line.split()
    i = bisect.bisect_right(names, (int(bank, 16), int(at, 16), '~')) - 1
    total[names[i][2].split('.')[0]] += float(clocks) / 8 / m['frames']
print(f"{'合計':10s}{sum(total.values()):9.0f}")
for n, c in total.most_common(24):
    print(f'{n:12s}{c:9.0f}')
