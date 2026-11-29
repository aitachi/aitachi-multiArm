"""Rebuild statistical tables and print-ready report from the checked-in measurements."""
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import median

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path("results/heldout")
REPO = "https://github.com/aitachi/aitachi-multiArm/blob/main/"
NAMES = {"drawer":"抽屉收纳","handoff":"悬空交接","fold":"方巾对折"}
METHODS = {"firm":"固定紧握","ppo":"离散 PPO","pca_token":"PCA＋PPO","routed_token":"PCA＋阶段双头","masked":"遮蔽任务词"}
COND = {"nominal":"正常标定","bias20":"位置估计 +20 mm"}


def read(path):
    with (OUT/path).open() as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with (OUT/name).open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def counts(rows, key="success"):
    return sum(int(r[key]) for r in rows)


def interval(s,n):
    z=1.96
    p=s/n
    c=p+z*z/(2*n)
    d=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)
    return [100*(c-d)/(1+z*z/n),100*(c+d)/(1+z*z/n)]


def subset(rows,**criteria):
    return [r for r in rows if all(r[k]==v for k,v in criteria.items())]


def table(head, rows):
    return "<table><thead><tr>"+"".join("<th>"+h+"</th>" for h in head)+"</tr></thead><tbody>"+"".join(
        "<tr>"+"".join(f"<td>{v}</td>" for v in row)+"</tr>" for row in rows)+"</tbody></table>"


def plot(steps,epochs):
    fig,axes=plt.subplots(2,2,figsize=(8.3,3.9),layout="constrained")
    specs=[(steps,"actor_loss","Clipped actor loss"),(steps,"critic_mse","Critic MSE"),
           (steps,"entropy","Action entropy (nats)"),(epochs,"reward","Mean training return")]
    for axis,(data,key,title) in zip(axes.ravel(),specs):
        for method,label,style in (("ppo","PPO","-"),("pca_token","PCA-PPO","--"),("routed_token","Routed PCA-PPO",":")):
            group=subset(data,method=method)
            x=sorted({int(r["epoch"]) for r in group})
            series=np.array([[np.mean([float(r[key]) for r in group if int(r["epoch"])==ep and int(r["train_seed"])==seed])
                               for ep in x] for seed in (17,29,43)])
            axis.plot(x,np.median(series,axis=0),style,label=label,color="black",linewidth=1.3)
            if method=="ppo":
                axis.fill_between(x,series.min(axis=0),series.max(axis=0),color=".85")
        axis.set_title(title,fontsize=10)
        axis.set_xlabel("Epoch",fontsize=8)
        axis.tick_params(labelsize=7)
        axis.grid(axis="y",color=".88",linewidth=.5)
    axes[0,0].legend(fontsize=7)
    fig.savefig(OUT/"ppo-training.svg")
    plt.close(fig)


def main():
    episodes=read("episodes.csv")
    keys={(r["seed"],r["task"],r["method"],r["condition"]) for r in episodes}
    assert len(episodes)==len(keys)==3000
    summary=[]
    for c in COND:
        for t in NAMES:
            for m in METHODS:
                v=subset(episodes,condition=c,task=t,method=m)
                assert {int(r["seed"]) for r in v}==set(range(11000,11100))
                s=counts(v);lo,hi=interval(s,len(v))
                summary.append(dict(condition=c,task=t,method=m,success=s,n=len(v),low95=round(lo,2),
                    high95=round(hi,2),p95_error_mm=round(float(np.percentile([float(r["final_error_mm"]) for r in v],95)),2),
                    median_depth_mm=round(median(float(r["peak_contact_depth_mm"]) for r in v),2)))
    write("summary.csv",summary)
    score_rows=[]
    for c in COND:
        for m in METHODS:
            cells=[f'{r["success"]}/100' for r in summary if r["condition"]==c and r["method"]==m]
            score_rows.append([COND[c],METHODS[m],*cells])
    vla_table=table(["观测条件","夹持／消融","收纳","交接","对折"],score_rows)
    paired={(r["condition"],r["task"],r["seed"],r["method"]):r["success"] for r in episodes}
    discordant=sum(paired[c,t,s,"firm"]!=v for (c,t,s,m),v in paired.items() if m=="ppo")
    details=[]
    for r in summary:
        if r["method"]=="ppo":
            details.append([COND[r["condition"]],NAMES[r["task"]],f'{r["success"]}/100',
                            f'{r["low95"]:.1f}–{r["high95"]:.1f}',r["p95_error_mm"],r["median_depth_mm"]])
    precision=table(["观测条件","任务","通过","95% 区间 (%)","终差 P95 (mm)","峰值穿入中位数 (mm)"],details)
    steps=read("refit/optimizer.csv");epochs=read("refit/epochs.csv");plot(steps,epochs)
    train_rows=[]
    for m in ("ppo","pca_token","routed_token"):
        v=subset(steps,method=m,epoch="38",inner="4")
        train_rows.append([METHODS[m],*[f'{median(float(r[k]) for r in v):.5f}' for k in ("actor_loss","critic_mse","entropy","exact_kl")]])
    train=table(["第 38 轮／内步 4","Actor loss","Critic MSE","动作熵","KL"],train_rows)
    parcel=read("parcel.csv")
    prows=[]
    for condition,name in (("nominal","常规"),("slick_heavy","重件／低摩擦")):
        for m,force in (("light","1 N"),("firm","4 N")):
            rows=subset(parcel,condition=condition,method=m)
            assert len(rows)==100
            prows.append([name,force,*[counts(rows,k) for k in ("grip1","lift1","turn1","grip2","lift2","success")]])
    ptable=table(["工况","单指上限","首夹四指接触","首提离台","首翻到位","二夹接触","二提离台","联合通过 /100"],prows)
    twin,dojo,home=map(read,["twin-actuated.csv","dojo-actuated.csv","dojo-home.csv"])
    assert list(map(len,(twin,dojo,home)))==[32,16,16]
    wrist=lambda group: median(float(r["wrist_travel_m"])*1000 for r in group)
    comp=read("transfer-components.csv")
    case="https://www.ambirobotics.com/media/ambi-robotics-automates-middle-mile-with-pitney-bowes"
    style="""@page{size:A4;margin:16mm 16mm 15mm}*{box-sizing:border-box}body{font:9pt/1.52 'Noto Sans CJK SC',sans-serif;color:#181818;margin:0}section{break-after:page}section:last-child{break-after:auto}header{border-bottom:1.5pt solid #222;padding-bottom:2mm;display:flex;justify-content:space-between;font-size:8pt}h1{font-size:19pt;line-height:1.3;margin:4mm 0 2mm}h2{font-size:12pt;margin:3mm 0 1mm}p{margin:1.3mm 0}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:8.6pt;margin:2mm 0}td,th{padding:.85mm 1.4mm;text-align:left;border-bottom:.45pt solid #bbb}th{background:#eee;border-top:1pt solid #222}img{width:100%}a{color:#111}footer{border-top:.6pt solid #777;margin-top:3mm;padding-top:1mm;font-size:8pt}"""
    def page(n,title,content):
        return f'<section><header><b>双臂操作实验报告　/　刘大大</b><span>2026.11.29　·　{n} / 4</span></header><h1>{title}</h1>{content}</section>'
    def refs(items):
        return '<footer>'+'　·　'.join(f'<a href="{url}">{label}</a>' for label,url in items)+'</footer>'
    p1=page(1,"扩大留出评测后，夹持 PPO 与固定紧握持平",f"""
    <p>同一批训练权重重新进入 MuJoCo，正常标定下三任务合计通过 290/300，单向注入 20 mm 位置偏差后通过 47/300。各任务分别评分。两种条件复用了相同的摆位。</p>
    <h2>测试单元与训练边界</h2><p>每个任务对种子 11000–11099 各生成 100 个初态，沿 x 轴在 ±13 mm 内采样。五种方法使用相同初态，正常标定和偏差条件各运行一次，共 3,000 回合。每个回合重新渲染 RGB 并运行完整物理过程。训练种子 17 固定用于新评测，附表中的训练复现另含 29、43。颜色、物体类别、相机姿态与任务词表固定。</p>
    {vla_table}<p>历史 8 摆位结果用于追溯。原 69/72 包含三个训练种子对 24 个条件的重复测量。在扩大测试中，PPO 与固定紧握在全部 600 个配对任务条件上有 {discordant} 个通过判定不一致。</p>
    <h2>通过率的不确定性与误差</h2>{precision}<p>区间为每个工况内 100 个摆位的 Wilson 95% 区间。终差统计包含失败回合，折布指标为边沿均距，另外两项为目标位置误差。穿入深度从 8 ms 间隔的负接触距离采样；属于仿真碰撞诊断。</p>
    """+refs([("逐回合记录",REPO+"results/heldout/episodes.csv"),("汇总与区间",REPO+"results/heldout/summary.csv"),("历史审计",REPO+"logs/tabletop-audit.json")]))
    p2=page(2,"从 RGB 和任务词到双臂关节，再到接触决策",f"""
    <p>256×192 俯视 RGB 按颜色阈值分割，列坐标质心结合相机几何估计目标 x。岭回归将任务词、阶段及其与 x 的交互项映射成左右腕 XYZ、两个夹爪指节目标和停止量。每任务 32 个脚本示教摆位，动作阶段由时钟推进。遮蔽指令时三个任务通道各取 1/3。这里测到受控词依赖，开放语言理解需另行验证。</p>
    <p>逆解以位置误差和加权姿态误差做阻尼最小二乘，限制增量与关节范围。两侧各 7 个臂关节、2 个指节由位置伺服驱动；MuJoCo 步长 2 ms。交接要求双爪重叠接触，之后接收臂独立运输并落桌。收纳要求开度超 65 mm、屉底承重及包围盒入屉。对折检查双抓片、抬边、网格镜像与终态高度。</p>
    <h2>两阶段 PPO 如何学习开度</h2><p>接触前在 1、7、14 mm 中选一个指节目标；接触后结合上一步动作与左右法向力再选一次。每回合回报等于成功指示量减去 0.012 × 峰值穿入毫米数。训练集为 3 任务 × 6 摆位 × 9 个两步分支，162 条确定性物理轨迹。每轮从缓存采样 48 回合，按标准化优势与 [0.8, 1.2] 概率比裁剪目标更新四次，critic 拟合回报。三方法 × 三种子 × 38 轮共 1,368 条优化记录。</p>
    <img src="ppo-training.svg"><p>每个点先在单种子内对该轮四次优化取均值，再取三种子中位数。回报取当轮 48 回合均值。灰带为普通 PPO 的三种子范围。训练误差来自本次重训，逐参数复核与归档一致。动作熵下降仅表明选择更集中。</p>
    {train}<p>PCA 压缩十维输入至五个主成分；阶段版按接触前后选择独立动作头。两者属于机制消融。现有实验无法给出原版 RL-Token 或 MARS 的横向排名。</p>
    """+refs([("策略与特征",REPO+"openarmx_project/tabletop/grasp_rl.py"),("重训逐步日志",REPO+"results/heldout/refit/optimizer.csv"),("参数复核",REPO+"results/heldout/refit/comparison.json")]))
    p3=page(3,"跨平台转移：机械臂能动，目标物仍未被抬起",f"""
    <p>本页检验关节命令能否直接迁移到另一种机械臂。源端以 RGB、交接指令及 PPO 生成每 8 ms 一次的 18 维命令。目标臂保留每侧前六个转动关节与两指目标，并裁剪到目标关节范围。目标端使用开环回放，源、目标相机标定及末端坐标没有重拟合。</p>
    {table(["测试","目标物理过程","结果","通过标准"],[["RoboTwin · handover_block","SAPIEN 3.0.0b1，ALOHA 双臂",f"{counts(twin)}/32","两功能点逐轴误差及右爪张开"],["RoboDojo · general_pickup","Isaac Sim 5.1 CPU PhysX，双 X5",f"{counts(dojo)}/16","目标物最终净抬升 >100 mm"],["RoboDojo · 保持零位","相同 16 个布局、相同执行时长",f"{counts(home)}/16","使用同一高度评分函数"]])}
    <h2>哪些组件来自上游，做了哪些适配</h2><p>RoboTwin 使用官方 ALOHA URDF、SRDF 和操作物尺寸、质量、摆位采样顺序，执行完整交接命令，使用上游 check_success。为无渲染环境去除视觉网格和指向缺失连杆的 SRDF 排除项。使用独立物理场景重建桌面，指爪开度以测得的关节位置归一化。32 次目标均未抬离初始高度。</p>
    <p>RoboDojo 取 ARX X5 公开布局组 0 的前 16 个样本，读取真实目标 USDZ、质量、摆位、两套 X5 USD 和桌面尺寸。只保留任务目标物，移除干扰物。原始 RGB 客户端在 RTX 启动阶段崩溃；改以同版 Kit 直接执行原生 CPU PhysX，每条动作走两个 4 ms 步。截取交接任务的起始、接近、夹持、提起四阶段，使用上游 is_lift 函数。左腕相对初始位的最大位移中位数为回放 {wrist(dojo):.1f} mm、零位对照 {wrist(home):.1f} mm。夹爪动作和物体运动必须分别取证。</p>
    <h2>局部评分为何容易高估能力</h2><p>另取 200 条源端交接轨迹，将释放时的水平误差迁移到 RoboTwin 尺寸的自由块；重置垂直姿态和速度，开爪条件固定成立，SAPIEN 再沉降 1 秒。仅末段评分正常组通过 {counts(subset(comp,condition="nominal"),"twin_release_pass")}/100，偏差组 {counts(subset(comp,condition="bias20"),"twin_release_pass")}/100。这个试验跳过接近和抓取，解释了局部得分与整段回放的落差。</p>
    <p>基准对比范围为定制的动作迁移测试。完整官方 RGB 闭环、全场景干扰和策略服务器评测仍缺数据。要检验可迁移的策略，应在目标图像上定位物体，标定腕部与夹指接触面，并重解目标臂 IK；直接丢弃第七轴无法保持末端位姿。</p>
    """+refs([("RoboTwin 任务","https://github.com/RoboTwin-Platform/RoboTwin/blob/4bbe122db2dd2c9221a866318e7667aa419c5664/envs/handover_block.py"),("RoboDojo 任务","https://github.com/RoboDojo-Benchmark/RoboDojo/blob/c3af1ac6ad7302c0c09d17f4b050fd3a5c68c921/task/RoboDojo/tasks/general_pickup.py"),("两套适配代码",REPO+"scripts/benchmarks")]))
    p4=page(4,"快递面单朝上：两次独立夹放与单工位试点",f"""
    <p>候选工位是单件扫码前的异常旁路。对于顶置读码器无法识读的小硬箱，双夹爪将箱体翻到面单朝上；第一次放稳并松爪后，才进行第二次夹持。可直接识读的包裹走原通道。项目侧面 GIF 为基于参考照片生成的 H3 动作示意。</p>
    <h2>四个指垫是否真正托住箱体</h2><p>在独立 MuJoCo 台架中，用约束伺服驱动两个腕部，每腕两根带力限的滑动指。自由刚性箱仅由接触和重力驱动，架高的窄台给翻转后的指垫提供退出间隙。初态以面单向下的箱体局部法向表示；第一次转 90°、落稳、松爪并撤离；从两侧重夹后再转 90°，面单向上落稳。左右两端同时夹持，关节臂的可达性、纸板形变和真实读码器留给工位测试。</p>
    {ptable}<p>每格固定 100 个配对种子 18000–18099，箱体初始横向偏差 ±5 mm。常规质量 0.10–0.40 kg、摩擦 0.25–0.85；重滑组 0.30–0.85 kg、摩擦 0.12–0.35。各列分别是阶段事件数。联合判据要求两次四指接触、独立离台超 35 mm、两次转向误差 ≤12°、承重且速度 &lt;10 mm/s 后松爪、撤爪后仍受台面支撑。终态位置距中心 ≤15 mm。几何朝上不等于条码成功解码。</p>
    <h2>对照行业案例和现场验收</h2><p>Ambi Robotics 公布了 Pitney Bowes 中转枢纽的投料、扫码和分拣部署。其 B 系列使用多吸盘与六面扫码隧道；这给出了顶置扫描加翻件方案需要比较的成熟工艺。本项目拥有仿真记录和动作示意，未取得本设备在快递站的现场验收单与逐件扫码日志。</p>
    <p>拟以一个旁路工位、人工兜底做影子测试。先以袋件、破损、超重、未知条码作为人工分流条件。再按预先冻结的重量、尺寸、胶带和朝向分层，交替测试人工翻面、固定工装、双夹爪三种流程。称重与识码独立于策略；两次夹持均记录夹爪反馈、离台、承重、释放及最终解码时间。只有解码内容与独立清单一致才回写。</p>
    <p>以进入旁路的全部合规件为首次成功率分母；记录重复处理、错码放行、跌落、破损、人工接管和恢复时长。节拍从入站检测至回写，报告 P50/P95 及每班净处理量。无法解码或握持不稳走人工；错码或破损需停机复核。每班扣除异常处理与维护人时后再比较收益。</p>
    """+refs([("翻件逐回合",REPO+"results/heldout/parcel.csv"),("台架源码",REPO+"openarmx_project/tabletop/parcel.py"),("企业公开案例",case),("扫码工艺","https://www.ambirobotics.com/ambisort-b-series/")]))
    (OUT/"evaluation.html").write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>刘大大 · 双臂操作评测</title><style>'+style+'</style>'+p1+p2+p3+p4+'</html>')
    artifacts = [p for p in OUT.rglob("*") if p.is_file() and p.suffix in {".csv",".npz",".gz",".svg"}]
    audit = {"base_commit":"06724e3","mujoco":"3.3.7","evaluation_seed_range":[11000,11099],
             "episodes":len(episodes),"paired_firm_ppo_disagreements":discordant,"parcel":len(parcel),
             "native_open_loop":{"RoboTwin":len(twin),"RoboDojo":len(dojo),"RoboDojo_home":len(home)},
             "sha256":{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(artifacts)}}
    Path("logs/heldout-audit.json").write_text(json.dumps(audit,indent=2)+"\n")


if __name__=="__main__":
    main()
