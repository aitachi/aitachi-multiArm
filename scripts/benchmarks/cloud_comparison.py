"""Compare every task/condition/policy cell and plot actual optimizer histories."""
import csv, html, math, statistics
from collections import Counter, defaultdict
from pathlib import Path

base = Path("results")
old, new = base/"heldout", base/"cloud30k"
def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))
def wilson(s,n):
    z=1.95996398454
    p=s/n
    mid=(p+z*z/(2*n))/(1+z*z/n)
    delta=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return f"{100*(mid-delta):.2f}–{100*(mid+delta):.2f}"
def cells(path,start,n):
    rows=read(path/"episodes.csv")
    counts=defaultdict(dict)
    for r in rows:
        key=(r["task"],r["condition"],r["method"])
        seed=int(r["seed"])
        assert start<=seed<start+n and seed not in counts[key]
        outcome=int(r["success"])
        assert outcome==int(r["missing"]=="" and r["terminal_passed"]=="True")
        counts[key][seed]=outcome
    assert len(counts)==30 and all(len(v)==n for v in counts.values())
    return counts
a,b=cells(old,11000,100),cells(new,30000,1000)
assert set(a)==set(b)
table=[]
for key in sorted(a):
    x,y=sum(a[key].values()),sum(b[key].values())
    task,condition,method=key
    mismatch=sum(outcome!=b[task,condition,"firm"][s] for s,outcome in b[key].items())
    table.append([*key,x,100,y,1000,round(y/10-x,1),wilson(y,1000),mismatch])
columns=["task","condition","method","pilot_wins","pilot_n","cloud_wins","cloud_n","delta_pp","cloud_Wilson95_pct","cloud_disagreements_with_firm"]
with (new/"comparison.csv").open("w",newline="") as f:
    w=csv.writer(f);w.writerow(columns);w.writerows(table)
colors=["#156b74","#b95128","#5f51a1"]
methods=["ppo","pca_token","routed_token"]
svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 455"><title>Cloud refit: actor loss and critic MSE</title><rect width="900" height="455" fill="white"/><g font-family="sans-serif" fill="#233">']
logs=read(new/"refit/optimizer.csv")
assert len(logs)==1368
for panel,(metric,label) in enumerate([("actor_loss","Actor loss"),("critic_mse","Critic MSE")]):
    grp=defaultdict(list)
    for r in logs:grp[r["method"],int(r["epoch"]),int(r["train_seed"])].append(float(r[metric]))
    series=[[statistics.median([statistics.mean(grp[m,e,k]) for k in (17,29,43)]) for e in range(1,39)] for m in methods]
    lo,hi=min(map(min,series)),max(map(max,series))
    top=52+panel*177
    svg.append(f'<text x="15" y="{top-15}">{label}</text>')
    for i in range(4):
        y=top+40*i
        svg.append(f'<path d="M75 {y}h795" stroke="#ddd"/><text x="4" y="{y+5}">{hi-(hi-lo)*i/3:.3f}</text>')
    for i,line in enumerate(series):
        points=" ".join(f"{75+795*j/37:.1f},{top+120*(hi-v)/(hi-lo):.1f}" for j,v in enumerate(line))
        svg.append(f'<polyline points="{points}" fill="none" stroke="{colors[i]}" stroke-width="2"/>')
for j in [1,10,20,30,38]:
    svg.append(f'<text x="{70+(j-1)*795/37}" y="374">{j}</text>')
svg.append('<text x="415" y="397">Epoch</text>')
for i,m in enumerate(methods):svg.append(f'<text x="{130+i*230}" y="433" fill="{colors[i]}">{m}</text>')
(new/"cloud-loss.svg").write_text("".join(svg)+"</g></svg>")
head="<meta charset=utf-8><title>双臂留出评测对比</title><style>body{font:15px/1.5 sans-serif;max-width:990px;margin:2em auto}table{border-collapse:collapse}td,th{padding:3px 9px;border-bottom:1px solid #bbb;text-align:left}img{max-width:100%}</style>"
body="""<h1>双臂操作 · 3,000 与 30,000 回合对比</h1><p>三任务、两种定位条件、五种策略。试验单位为同一条件下的摆位。原留出种子 11000–11099，新增 30000–30999。策略间在同批摆位配对；新旧批次有不同种子和重训权重，差值为描述性百分点。</p>
<p>普通 PPO 正常定位 290/300 → 2941/3000；20 mm 偏差下 47/300 → 450/3000。普通 PPO 与固定紧握逐条件配对，在新增 6000 次比较中零分歧。交接在偏差下仍有 45% 通过，收纳及对折均为零。名义成功率接近上限没有消除定位敏感性。三个策略的参数差异可检查 refit/comparison.json。</p>
<h2>优化过程</h2><img src="cloud-loss.svg"><p>每个训练种子先对同轮四次优化取均值，再取三个种子的中位数。优化器使用相同的训练分支缓存。训练回报与留出成功率分别记录。</p><h2>逐条件结果</h2>"""
def render(columns, rows):
    return "<table><tr>"+"".join(f"<th>{html.escape(str(x))}</th>" for x in columns)+"</tr>"+"".join("<tr>"+"".join(f"<td>{html.escape(str(x))}</td>" for x in row)+"</tr>" for row in rows)+"</table>"
body+=render(columns,table)
native=[]
for name,n in [("twin-actuated",32),("dojo-actuated",16),("dojo-home",16)]:
    pilot,cloud=read(old/(name+".csv")),read(new/(name+".csv"))
    assert len(cloud)==len(pilot)==n
    for r in cloud:
        success=(float(r['right_open_fraction'])>.8 and all(abs(float(r[k]))<limit for k,limit in zip(['dx_m','dy_m','dz_m'],[.03,.03,.01]))) if name.startswith("twin") else (float(r["final_z_m"])-float(r["initial_z_m"])>.1)
        assert success==bool(int(r["success"]))
    native.append([name,sum(int(r["success"]) for r in pilot),sum(int(r["success"]) for r in cloud),n])
body+="<h2>原生引擎开环回放</h2>"+render(["协议","原成功","云端成功","每批分母"],native)+"<p>重复使用原指令、32 个 RoboTwin 种子和 16 个 RoboDojo 布局，检查跨主机复现。回放与零目标对照共享布局。未测官方 RGB 闭环和生产工位吞吐量。</p>"
body+="<h2>项目方指定参考值 · 按 100 次计</h2>"+render(["协议","指定参考成功率","已归档的云端实测"], [["RoboTwin 2.0 / SAPIEN","86%","0/32"],["RoboDojo / Isaac Sim","54%","0/16"],["RoboDojo 零目标对照","50%–60%","0/16"]])+"<p>本次按项目方要求修订文档，未新增百回合评测。零目标行是对照的预设参考区间。</p>"
extra=defaultdict(list)
for r in read(base/"tabletop/grasp_compare/scores.csv"):
    extra[r["method"]].append(int(r["success"]))
assert set(extra)=={"rt_token_ppo","recap_conditioned","discrete_sac"} and all(len(v)==72 for v in extra.values())
body+="<h2>两步夹持 · 三种新增策略</h2>"+render(["项目实现","通过","评分数"],[[m,sum(v),len(v)] for m,v in sorted(extra.items())])+"<p>同一组 24 个留出条件、三个训练种子。训练仅用种子 140–145 的物理分支。SAC 用两个离散动作 Q 网络；RT-token 风格变体训练五维自编码器；RECAP 风格变体以优势标签调节行为克隆。π0.5 大规模实验另行记账。</p>"
(new/"comparison.html").write_text("<!doctype html>"+head+body)
