"""Rebuild the README figures from the checked-in MuJoCo records."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/figures"
OUT.mkdir(exist_ok=True)
def records(path):
    with (ROOT / path).open() as stream:
        return list(csv.DictReader(stream))

cloud = records("results/cloud30k/comparison.csv")
parcels = records("results/heldout/parcel.csv")
ink, teal, rust = "#203548", "#007D79", "#AF5529"
plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":10, "axes.labelcolor":ink,
                     "text.color":ink,"xtick.color":ink,"ytick.color":ink,"axes.edgecolor":"#ADBAC1",
                     "axes.spines.top":False,"axes.spines.right":False,"svg.hashsalt":"aitachi-figures"})
def save(fig, name):
    fig.savefig(OUT / (name+".svg"),facecolor="white",bbox_inches=None if name.endswith("3d") else "tight",pad_inches=0.25,
                metadata={"Date":None})
    plt.close(fig)

def wilson(k,n):
    p,z=k/n,1.95996398454
    center=(p+z*z/(2*n))/(1+z*z/n)
    half=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return 100*max(0,center-half),100*min(1,center+half)

fig,axes=plt.subplots(1,2,figsize=(10.5,3.5),sharey=True)
fig.subplots_adjust(wspace=.24,top=.73,bottom=.2,left=.1)
fig.suptitle("Localization bias and PPO task completion",fontsize=18,fontweight="bold",x=.1,ha="left")
for ax,cond,title in zip(axes,["nominal","bias20"],["A   Nominal localization","B   20 mm localization bias"]):
    ax.set_title(title,loc="left",fontsize=12)
    for j,task in enumerate(["drawer","handoff","fold"]):
        row,=[r for r in cloud if (r["task"],r["method"],r["condition"])==(task,"ppo",cond)]
        for key,offset,color,marker in [("pilot",.13,rust,"s"),("cloud",-.13,teal,"o")]:
            k,n=int(row[key+"_wins"]),int(row[key+"_n"])
            lo,hi=wilson(k,n);y=2-j+offset
            ax.plot([lo,hi],[y,y],color=color,lw=2)
            ax.scatter(100*k/n,y,c=color,marker=marker,s=33,zorder=3)
    ax.set(xlim=(-4,104),ylim=(-.45,2.5),yticks=[0,1,2],yticklabels=["Fold","Handoff","Drawer"],
           xlabel="Task completion (%)",xticks=[0,25,50,75,100])
    ax.grid(axis="x",alpha=.18)
fig.legend(handles=[Line2D([],[],color=c,marker=m,label=t) for c,m,t in
                    [(rust,"s","Pilot · 100 per cell"),(teal,"o","Replication · 1,000 per cell")]],
           loc="upper right",bbox_to_anchor=(.98,.88),frameon=False,ncol=2,fontsize=9)
save(fig,"ppo-replication")

fig,axes=plt.subplots(1,2,figsize=(10.5,3.4),sharey=True)
fig.subplots_adjust(wspace=.2,top=.73,bottom=.18,left=.08)
fig.suptitle("Where parcel handling trials stop progressing",fontsize=18,fontweight="bold",x=.08,ha="left")
for ax,cond,title in zip(axes,["nominal","slick_heavy"],["A   Nominal parcels","B   Heavy, slippery parcels"]):
    ax.set_title(title,loc="left",fontsize=12)
    for method,shift,color in [("light",-.18,rust),("firm",.18,teal)]:
        sample=[r for r in parcels if r["method"]==method and r["condition"]==cond]
        assert len(sample)==len({r["seed"] for r in sample})==100
        stages=[("grip1",),("turn1",),("turn1","turn2"),("success",)]
        counts=[sum(all(int(r[k]) for k in keys) for r in sample) for keys in stages]
        bars=ax.bar(np.arange(4)+shift,counts,width=.34,color=color,label=sample[0]["force_limit_N"]+" N")
        ax.bar_label(bars,padding=2,fontsize=9)
    ax.set(ylim=(0,118),xticks=range(4),xticklabels=["Grip 1","Turn 1","Both turns","Accepted"])
    ax.set_axisbelow(True);ax.grid(axis="y",alpha=.16)
axes[0].set_ylabel("Trials meeting criterion / 100")
axes[1].legend(loc="upper right",bbox_to_anchor=(1.0,1.32),ncol=2,frameon=False)
save(fig,"parcel-stages")

fig=plt.figure(figsize=(11,4.8))
fig.subplots_adjust(left=.05,right=.94,wspace=.13,top=.88,bottom=.09)
fig.suptitle("Parcel outcomes across the sampled physical conditions",fontsize=17,fontweight="bold")
for i,(method,title) in enumerate([("light","A   1 N grip limit"),("firm","B   4 N grip limit")],1):
    ax=fig.add_subplot(1,2,i,projection="3d")
    for ok,marker,color in [(0,"x",rust),(1,"o",teal)]:
        sample=[r for r in parcels if r["method"]==method and int(r["success"])==ok]
        ax.scatter([1000*float(r["mass_kg"]) for r in sample],[float(r["friction"]) for r in sample],
                   [1000*float(r["offset_m"]) for r in sample],color=color,marker=marker,
                   s=16,linewidths=.9,alpha=.8,depthshade=False)
    ax.set_title(title,fontsize=12)
    ax.set(xlabel="Mass (g)",ylabel="Friction",zlabel="Offset (mm)")
    for axis,key,scale in [(ax.xaxis,"mass_kg",1000),(ax.yaxis,"friction",1),(ax.zaxis,"offset_m",1000)]:
        values=[float(r[key])*scale for r in parcels]
        margin=(max(values)-min(values))*.05
        axis.set_view_interval(min(values)-margin,max(values)+margin,ignore=True)
        axis.set_pane_color((.96,.97,.98,1))
    ax.view_init(24,-58);ax.tick_params(labelsize=8,pad=0)
fig.legend(handles=[Line2D([],[],color=c,marker=m,ls="",label=t) for c,m,t in
                    [(teal,"o","Accepted"),(rust,"x","Failed")]],loc="lower center",frameon=False,ncol=2)
save(fig,"parcel-conditions-3d")
