"""Lab 4: parse S's log, compute 1-minute noise/resolution and the breath response, plot."""
import re, sys, json, statistics as st
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
ANSI = re.compile(r'\x1b\[[0-9;]*[a-zA-Z]')
raw = open(sys.argv[1] if len(sys.argv) > 1 else 'logs/lab4_S.log', 'rb').read().decode('utf-8', 'ignore')
R = re.compile(r'\[(\d\d):(\d\d):(\d\d)\.(\d{3}),\d{3}\] <inf> reading: ds18b20: ([\d.]+) C')
pts = [(int(h)*3600+int(m)*60+int(s)+int(ms)/1000, float(t)) for h, m, s, ms, t in R.findall(ANSI.sub('', raw))]
noise = [p for p in pts if 6*60+4 <= p[0] <= 7*60+4]          # first `log on` block (00:06:04-00:07:04)
breath = [p for p in pts if 8*60+20 <= p[0] <= 9*60+52]        # second block (00:08:20-00:09:52)
vals = [t for _, t in noise]; steps = sorted({round(abs(b-a), 4) for a, b in zip(vals, vals[1:]) if b != a})
diffs = [b-a for a, b in zip(vals, vals[1:])]
base = breath[0][1]; peak = max(breath, key=lambda p: p[1]); half = base + (peak[1]-base)/2
t_start = max(p[0] for p in breath if p[0] < peak[0] and p[1] <= base)       # last sample at baseline
t_half = next(p[0] for p in breath if p[0] > t_start and p[1] >= half)
t_half_down = next(p[0] for p in breath if p[0] > peak[0] and p[1] <= half)
res = dict(noise_n=len(vals), noise_min=min(vals), noise_max=max(vals), noise_range=round(max(vals)-min(vals), 3),
           noise_stdev=round(st.pstdev(vals), 3), sample_to_sample_stdev=round(st.pstdev(diffs), 3), steps=steps,
           breath_base=base, breath_peak=peak[1], breath_rise=round(peak[1]-base, 2), half_level=round(half, 2),
           t_start=t_start, t_half_up=t_half, half_rise_s=round(t_half-t_start, 1), t_peak=peak[0],
           half_fall_s=round(t_half_down-peak[0], 1))
print(json.dumps(res, indent=1)); json.dump(res, open('sensor_results.json', 'w'), indent=1)
fig, ax = plt.subplots(1, 2, figsize=(10, 3.8), dpi=150)
t0 = noise[0][0]; ax[0].step([p[0]-t0 for p in noise], vals, where='post', color='#257de0', lw=2)
ax[0].set_title('1 min sin tocar (00:06:04–00:07:04)', loc='left', fontsize=10); ax[0].set_xlabel('s'); ax[0].set_ylabel('°C')
ax[0].text(2, min(vals)+0.02, f"pasos de 1/16 = 0,0625 °C · deriva {res['noise_range']} °C", fontsize=8, color='#666')
t0 = breath[0][0]; ax[1].plot([p[0]-t0 for p in breath], [p[1] for p in breath], '-o', ms=3, color='#f47230', lw=2)
ax[1].axhline(half, color='#999', ls=':', lw=1); ax[1].text(60, half+0.05, f'mitad de la subida ({half:.2f} °C)', fontsize=8, color='#666')
ax[1].set_title(f"Soplido: +{res['breath_rise']} °C, mitad en ≈{res['half_rise_s']} s", loc='left', fontsize=10); ax[1].set_xlabel('s desde 00:08:20')
for a in ax: a.spines[['top', 'right']].set_visible(False); a.grid(axis='y', color='#eee')
fig.tight_layout(); fig.savefig('ds18b20_ruido_soplido.png')
