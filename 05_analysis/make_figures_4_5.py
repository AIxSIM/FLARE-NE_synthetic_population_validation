# -*- coding: utf-8 -*-
"""Figures 4 and 5 for the manuscript (v8: Fig 5 annotation revised after 2nd review). Values: Fig 4a 0729 pair from verified notes, 0910 pair computed 2026-10-15;
Fig 4b 0910 pair computed; Fig 5 Table 8.7."""
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, numpy as np, os
OUT='/mnt/user-data/outputs/figures'; os.makedirs(OUT,exist_ok=True)
BLUE,ORANGE,AQUA,YELLOW='#2a78d6','#eb6834','#1baf7a','#eda100'
INK,MUTE,GRID='#0b0b0b','#52514e','#d9d9d6'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.edgecolor':MUTE,'axes.labelcolor':INK,'xtick.color':INK,'ytick.color':INK,'axes.spines.top':False,'axes.spines.right':False})

def save(fig,name):
    fig.savefig(f'{OUT}/{name}.pdf',bbox_inches='tight')
    fig.savefig(f'{OUT}/{name}.png',dpi=300,bbox_inches='tight')
    fig.savefig(f'{OUT}/{name}.tif',dpi=300,bbox_inches='tight',pil_kwargs={'compression':'tiff_lzw'})

# ---------------- Figure 4 ----------------
fig,(ax1,ax2)=plt.subplots(1,2,figsize=(10,4.2),gridspec_kw={'width_ratios':[1.15,1]})
# (a) defection by distrust stratum, A vs B, two run pairs
groups=[('Run-1 pair (0729)',{'A':(98.4,2.4),'B':(2.9,1.4)}),('Run-3 pair (0910)',{'A':(94.3,0.0),'B':(0.0,0.1)})]
x=np.arange(2); w=0.17
for gi,(glabel,vals) in enumerate(groups):
    base=gi
    bars=[('A',0,vals['A'][0],BLUE,1.0,'A, distrust ≥ 4'),('A',1,vals['A'][1],BLUE,0.35,'A, distrust < 4'),
          ('B',2,vals['B'][0],ORANGE,1.0,'B, distrust ≥ 4'),('B',3,vals['B'][1],ORANGE,0.35,'B, distrust < 4')]
    for arm,k,v,c,a,lab in bars:
        xx=base-1.5*w+k*w
        ax1.bar(xx,v,width=w-0.02,color=c,alpha=a,edgecolor='white',linewidth=0.8,label=lab if gi==0 else None)
        ax1.text(xx,v+1.5,f'{v:.1f}' if v>=1 else f'{v:.1f}',ha='center',va='bottom',fontsize=8,color=INK)
ax1.set_xticks(x); ax1.set_xticklabels([g[0] for g in groups])
ax1.set_ylabel('Personas stating defection from shelter-in-place\n(F18 ≥ 4), %'); ax1.set_ylim(0,108)
ax1.yaxis.grid(True,color=GRID,linewidth=0.6); ax1.set_axisbelow(True)
ax1.legend(frameon=False,fontsize=8,loc='upper right',ncol=1,title='Arm × stratum',title_fontsize=8)
ax1.set_title('(a) Defection by shelter-distrust stratum: label exposed (A) vs withheld (B)',fontsize=9.5,loc='left',color=INK)
# (b) mechanism correlations dumbbell (0910 pair)
items=[('Shelter-in-place distrust ↔ F6 under S1',0.711,0.025),('Government trust ↔ F6 under S2',-0.564,-0.111)]
for i,(lab,a,b) in enumerate(items):
    y=1-i
    ax2.plot([a,b],[y,y],color=MUTE,linewidth=2,zorder=1)
    ax2.scatter([a],[y],s=90,color=BLUE,zorder=3,edgecolor='white',linewidth=1.5)
    ax2.scatter([b],[y],s=90,color=ORANGE,zorder=3,edgecolor='white',linewidth=1.5)
    ax2.text(a,y+0.13,f'{a:+.3f}',ha='center',fontsize=8,color=INK); ax2.text(b,y+0.13,f'{b:+.3f}',ha='center',fontsize=8,color=INK)
    ax2.text(0,y-0.22,lab,ha='center',fontsize=8.5,color=MUTE)
ax2.axvline(0,color=GRID,linewidth=1,zorder=0)
ax2.set_xlim(-0.8,0.9); ax2.set_ylim(-0.6,1.5); ax2.set_yticks([]); ax2.spines['left'].set_visible(False)
ax2.set_xlabel('Pearson r (attribute value × response), Run-3 pair (0910)')
ax2.scatter([],[],color=BLUE,s=60,label='Simulation arm A (label exposed)'); ax2.scatter([],[],color=ORANGE,s=60,label='Validation arm B (label withheld)')
ax2.legend(frameon=False,fontsize=8,loc='upper left')
ax2.set_title('(b) "Mechanism" correlations with and without the label',fontsize=9.5,loc='left',color=INK)
fig.tight_layout(w_pad=2.5); save(fig,'Fig4_two_sided_manipulation_check'); plt.close(fig)

# ---------------- Figure 5 ----------------
runs=['Run 1\n(B-0729)','Run 2\n(B-0901)','Run 3\n(B-0910)']
eff={'S1 shelter-in-place':[-1.423,-1.051,-0.876],'S2 restraint advisory':[-0.736,-1.009,-0.926],
     'S3 designated shelter':[-0.181,-0.783,-0.634],'S4 staged departure':[-0.873,-0.585,-0.451]}
cols={'S1 shelter-in-place':BLUE,'S2 restraint advisory':ORANGE,'S3 designated shelter':AQUA,'S4 staged departure':YELLOW}
fig,ax=plt.subplots(figsize=(7.2,4.6))
xs=np.arange(3)
for k,v in eff.items():
    ax.plot(xs,v,color=cols[k],linewidth=2,marker='o',markersize=7,markeredgecolor='white',markeredgewidth=1.2,label=k)
    # rank labels
    for xi,val in zip(xs,v):
        pass
# ranks per run
for xi in xs:
    order=sorted(eff.items(),key=lambda kv:kv[1][xi])
    for rank,(k,v) in enumerate(order,1):
        ax.annotate(f'{rank}',(xi,v[xi]),xytext=(9 if xi<2 else -11,0),textcoords='offset points',fontsize=7.5,color=MUTE,va='center',ha='left' if xi<2 else 'right')
# direct labels at right end, spread to avoid collisions
ends=sorted([(v[2],k) for k,v in eff.items()])
ys=[e[0] for e in ends]
for i in range(1,len(ys)):
    if ys[i]-ys[i-1]<0.075: ys[i]=ys[i-1]+0.075
for (yv,k),yy in zip(ends,ys):
    ax.text(2.14,yy,k,fontsize=8.5,color=INK,va='center')
# noise annotation placed in free space with a leader
ax.annotate('S1–S2 order reverses between Runs 2 and 3\n(within-run paired 95% CIs exclude 0 in both)',xy=(2.0,-0.90),xytext=(1.25,-1.32),fontsize=7.5,color=MUTE,ha='center',va='center',
            arrowprops=dict(arrowstyle='-',color=MUTE,lw=0.8,shrinkB=6))
ax.axhline(0,color=GRID,linewidth=1); ax.yaxis.grid(True,color=GRID,linewidth=0.6); ax.set_axisbelow(True)
ax.set_xticks(xs); ax.set_xticklabels(runs); ax.set_xlim(-0.3,3.1)
ax.set_ylabel('Change in mean F6 from no-guidance baseline S0\n(scale points, validation arm)')
ax.set_ylim(-1.6,0.1)
ax.set_title('Official-message effects reproduce in direction; no stable ranking across runs',fontsize=9.5,loc='left',color=INK)
ax.text(-0.3,-1.55,'Small numerals = rank within run (1 = largest reduction).',fontsize=7.5,color=MUTE)
fig.tight_layout(); save(fig,'Fig5_condition_effects_across_runs'); plt.close(fig)
print('ok')
