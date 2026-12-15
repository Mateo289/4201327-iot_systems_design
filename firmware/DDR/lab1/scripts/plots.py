import json, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
D=json.load(open('datos_lab1.json')); R=D['res']
C={'TX0':'#257de0','TX20':'#f47230','CORR':'#00b894'}; T1,T2='#191919','#666666'
plt.rcParams.update({'font.size':10,'axes.edgecolor':'#cccccc','axes.labelcolor':T1,'xtick.color':T2,'ytick.color':T2,'axes.spines.top':False,'axes.spines.right':False})
def pts(rows,ia=3,ib=4):
    a=[(r[0],r[ia]) for r in rows if r[ia] is not None]; b=[(r[0],r[ib]) for r in rows if r[ib] is not None]; return a,b
fig,ax=plt.subplots(figsize=(8,5),dpi=150)
for key,rows,lab in (('TX0',D['TX0_S1']+D['TX0_S2'],'Patio, TX 0 dBm'),('TX20',D['TX20'],'Patio, TX 20 dBm')):
    a,b=pts(rows)
    ax.scatter(np.log10([d for d,_ in a]),[r for _,r in a],s=36,marker='o',color=C[key],edgecolor='white',lw=1.5,zorder=3,label=f'{lab} (RSSI medido en A)')
    ax.scatter(np.log10([d for d,_ in b]),[r for _,r in b],s=40,marker='^',color=C[key],edgecolor='white',lw=1.5,zorder=3,label=f'{lab} (RSSI medido en B)')
    x=np.linspace(0,np.log10(85 if key=='TX20' else 55),50); ax.plot(x,R[key]['P1']+R[key]['slope']*x,color=C[key],lw=2,alpha=.8)
    ax.text(x[-1]+.02,R[key]['P1']+R[key]['slope']*x[-1],f"ajuste: n={R[key]['n']}, σ={R[key]['sigma']} dB",color=T1,fontsize=8.5,va='center')
c=D['CORR']; ax.scatter(np.log10([r[0] for r in c]),[r[2] for r in c],s=40,marker='s',color=C['CORR'],edgecolor='white',lw=1.5,zorder=3,label='Pasillo con obstáculos, TX 0 dBm (día 1, A)')
x=np.linspace(0,np.log10(20),20); ax.plot(x,R['CORR']['P1']+R['CORR']['slope']*x,color=C['CORR'],lw=2,alpha=.8,ls='--')
ax.axhline(-78,color=T2,lw=1,ls=':'); ax.text(0.01,-77,'umbral práctico −78 dBm (PER ≤ 2 %)',color=T2,fontsize=8.5)
ax.axhline(-100,color=T2,lw=1,ls=':'); ax.text(0.01,-99,'sensibilidad nominal −100 dBm',color=T2,fontsize=8.5)
ticks=[1,2,5,10,20,40,80]; ax.set_xticks(np.log10(ticks)); ax.set_xticklabels([f'{t} m\n({np.log10(t):.2f})' for t in ticks])
ax.set_xlabel('Distancia — eje en log10(d)'); ax.set_ylabel('RSSI promedio del vecino (dBm)'); ax.set_ylim(-105,-25); ax.set_xlim(-.05,2.35)
ax.grid(axis='y',color='#eeeeee'); ax.legend(fontsize=7.5,frameon=False,loc='lower left',bbox_to_anchor=(0,.08))
ax.set_title('RSSI vs log10(distancia) — canal 25, ESP32-C6, Lab 1',color=T1,loc='left',fontsize=11)
fig.tight_layout(); fig.savefig('rssi_vs_log10d.png'); plt.close(fig)
# PER vs distance
fig,ax=plt.subplots(figsize=(8,4),dpi=150)
for key,rows,lab in (('TX0',D['TX0_S2'],'TX 0 dBm (serie 2)'),('TX20',D['TX20'],'TX 20 dBm')):
    d=[r[0] for r in rows]
    ax.plot(d,[r[1] for r in rows],'-o',color=C[key],lw=2,ms=6,mec='white',mew=1.5,label=f'{lab}, A→B')
    ax.plot(d,[r[2] for r in rows],'--^',color=C[key],lw=2,ms=6,mec='white',mew=1.5,label=f'{lab}, B→A')
ax.set_ylim(-0.1,1500); ax.axhline(1,color=T2,lw=1,ls=':'); ax.text(66,0.75,'objetivo PER 1 %',color=T2,fontsize=8.5)
ax.set_yscale('symlog',linthresh=1); ax.set_yticks([0,1,2,5,10,20,50,100]); ax.set_yticklabels(['0','1','2','5','10','20','50','100'])
ax.set_xlabel('Distancia (m)'); ax.set_ylabel('Pérdida de paquetes (%), 100 pings'); ax.grid(axis='y',color='#eeeeee')
ax.annotate('falla a 50 m\n(92 % / 43 %)',xy=(50,92),xytext=(58,30),fontsize=8.5,color=T1,arrowprops=dict(arrowstyle='-',color=T2))
ax.legend(fontsize=8,frameon=False,loc='upper left',bbox_to_anchor=(0.0,1.0),ncol=2); ax.set_title('Pérdida de paquetes vs distancia — patio abierto, canal 25',color=T1,loc='left',fontsize=11)
fig.tight_layout(); fig.savefig('per_vs_distancia.png'); plt.close(fig)
