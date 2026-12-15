"""Segment an OpenThread shell log by '#' markers; per segment keep every 100-ping
summary and the last neighbor-table row."""
import re, sys, json
SUM = re.compile(r'(\d+) packets transmitted, (\d+) packets received\. Packet loss = ([\d.]+)%\.(?: Round-trip min/avg/max = (\d+)/([\d.]+)/(\d+) ms)?')
ROW = re.compile(r'^\|\s+[RC]\s+\|\s+(0x[0-9a-f]+)\s+\|\s+\d+\s+\|\s+(-?\d+)\s+\|\s+(-?\d+)\s+\|\s+(\d)\s+\|')
def parse(path):
    segs, cur = [], {'marker': '(start)', 'line': 0, 'pings': [], 'nbr': None}
    for i, raw in enumerate(open(path, errors='ignore'), 1):
        line = raw.rstrip('\r\n')
        m = re.match(r'^uart:~\$ (#.*)$', line)
        if m:
            segs.append(cur); cur = {'marker': m.group(1).strip(), 'line': i, 'pings': [], 'nbr': None}; continue
        s = SUM.search(line)
        if s and s.group(1) == '100':
            cur['pings'].append({'line': i, 'tx': 100, 'rx': int(s.group(2)), 'loss': float(s.group(3)),
                                 'min': s.group(4) and int(s.group(4)), 'avg': s.group(5) and float(s.group(5)),
                                 'max': s.group(6) and int(s.group(6)), 'text': SUM.search(line).group(0)})
        r = ROW.search(line.split('uart:~$')[-1] if 'uart' in line else line)
        if r:
            cur['nbr'] = {'line': i, 'rloc16': r.group(1), 'avg': int(r.group(2)), 'last': int(r.group(3)), 'lq': int(r.group(4))}
    segs.append(cur)
    return segs
if __name__ == '__main__':
    for s in parse(sys.argv[1]):
        if s['pings'] or s['nbr']:
            print(json.dumps({k: s[k] for k in ('marker', 'line')}), [ (p['line'], p['loss'], p['avg'], p['max']) for p in s['pings']], s['nbr'])
