"""Lab 2: parse A's log, find the three tractor runs, compute outage per run and plot RTT vs time."""
import re, sys, json
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
ANSI = re.compile(r'\x1b\[[0-9;]*[a-zA-Z]')
RAW = open(sys.argv[1] if len(sys.argv) > 1 else 'logs/lab2_A.log', 'rb').read().decode('utf-8', 'ignore')
L = [ANSI.sub('', l).replace('\r', '') for l in RAW.split('\n')]  # line numbers as in a text editor
runs, cur = [], None
for i, l in enumerate(L, 1):
    m = re.match(r'^uart:~\$ ot ping \S+ 64 120 1\s*$', l)
    if m and cur is None: cur = {'line': i, 'pts': []}; runs.append(cur); continue
    s = re.search(r'icmp_seq=(\d+) hlim=\d+ time=(\d+)ms', l)
    if s and cur: cur['pts'].append((int(s[1]), int(s[2])))
    if 'packets transmitted' in l and cur:
        cur['summary'] = re.sub(r'uart:~\$ ?', '', l).strip(); cur['sumline'] = i; cur = None
def med(v):
    v = sorted(v); return v[len(v) // 2]
res = []
for k, r in enumerate(runs, 1):
    seq = [p[0] for p in r['pts']]; s0 = seq[0]
    gaps = sorted(((seq[j + 1] - seq[j], seq[j], seq[j + 1]) for j in range(len(seq) - 1)), reverse=True)
    g = gaps[0]
    res.append(dict(run=k, first=s0, last_before=g[1], first_after=g[2], lost_outage=g[0] - 1, outage_s=g[0],
                    received=len(seq), rtt_before=med([t for q, t in r['pts'] if q <= g[1]]),
                    rtt_after=med([t for q, t in r['pts'] if q >= g[2]]),
                    summary=r['summary'], line=r['line'], sumline=r['sumline']))
print(json.dumps(res, indent=1)); json.dump(res, open('tractor_runs.json', 'w'), indent=1)
C = ['#257de0', '#f47230', '#00b894']
fig, ax = plt.subplots(figsize=(8, 4), dpi=150)
for k, r in enumerate(runs):
    s0 = r['pts'][0][0]
    ax.plot([q - s0 for q, _ in r['pts']], [t for _, t in r['pts']], 'o', ms=3.5, color=C[k], label=f"Corrida {k+1}: corte {res[k]['outage_s']} s")
ax.axhspan(29, 33, color='#eeeeee', zorder=0); ax.text(62, 33.6, '2 saltos por B (≈ 31 ms)', fontsize=8.5, color='#666666')
ax.text(62, 12.3, '1 salto directo A→C por enlace LQ 1 (≈ 16 ms)', fontsize=8.5, color='#666666')
ax.set_xlabel('Tiempo desde el inicio de la corrida (s, 1 ping/s)'); ax.set_ylabel('RTT del ping A→C (ms)')
ax.set_ylim(10, 36); ax.spines[['top', 'right']].set_visible(False); ax.grid(axis='y', color='#eeeeee')
ax.legend(frameon=False, fontsize=8.5, loc='center right')
ax.set_title('Prueba del tractor: B desconectada a los ≈ 12–16 s (huecos = pings perdidos)', loc='left', fontsize=11)
fig.tight_layout(); fig.savefig('tractor_rtt.png')
