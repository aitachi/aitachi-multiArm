"""Audit raw tabletop outcomes, then generate the bilingual repository's detailed results page."""
from pathlib import Path
from statistics import mean
import csv
import gzip
import hashlib
import json
from collections import Counter
root=Path("results/audit_v2")
data=root/"tabletop"
def read(path):return list(csv.DictReader(path.open()))
def n_ok(rows):return f"{sum(r['success'] in ('1','True') for r in rows)}/{len(rows)}"
manifest=json.loads((data/"manifest.json").read_text())
for name,sha in manifest["artifact_sha256"].items():
    assert hashlib.sha256((data/name).read_bytes()).hexdigest()==sha,name
for name,sha in manifest["source_sha256"].items():
    assert hashlib.sha256((Path("openarmx_project/tabletop")/name).read_bytes()).hexdigest()==sha,name
rows=read(data/"fresh-eval.csv")
epochs=read(data/"epochs.csv"); updates=read(data/"optimizer.csv")
assert len(rows)==288 and len(epochs)==342 and len(updates)==1368
with gzip.open(data/"sampled-episodes.jsonl.gz","rt") as stream:
    assert sum(1 for _ in stream)==16416
with gzip.open(data/"rollout-traces.jsonl.gz","rt") as stream:
    traces=[json.loads(line) for line in stream]
assert len(traces)==len(rows)
for r,t in zip(rows,traces):
    assert (r["task"],int(r["seed"]),r["method"],int(r["train_seed"]),r["condition"])==(t["task"],t["placement"],t["method"],t["train_seed"],t["condition"])
    assert int(r["success"])==int(t["terminal_passed"] and not t["missing_events"])
doc="""# 双臂策略训练与物理复验 / Training and evaluation audit

本轮修复了模仿策略输出的夹爪目标存在浮点误差时，强化学习开度可能未写入执行层的问题。重新加载权重，在新摆位执行 **288 次全流程 MuJoCo 回合**。每个方法、扰动和训练种子共享相同的 12 个任务摆位；物理执行次数与独立工况数分别统计。

## 路径模仿和两次夹持决策

受控任务词、俯视 RGB 颜色质心与阶段索引预测两组 XYZ 与开度及终止位。VLA 是闭式岭回归，在 1、4、16、32 个训练摆位分别重拟合。8 个独立验证摆位只用于计分。单摆位验证六个坐标分量 RMSE 为 79.73 mm；四摆位时低于 0.001 mm。该误差衡量规则化教师目标拟合，闭环成功还受定位、接触、逆解影响。[所有拟合误差与时间](tabletop/vla-fit.csv)

离散 PPO 输入任务、阶段、上次动作和两侧接触力。PCA-token 先用训练数据将十维特征投影到五维，保留 98.4% 方差；routed-token 再按已知阶段选策略头。两者分别检验压缩与分路计算，未复现 RL Token / MARS 的完整预训练和学习路由。三种方法都以相同六个训练摆位的 162 条物理分支训练，动作是 1、7、14 mm 三档指节开度。两次决策共享终局回报（成功值减去 0.012 × 毫米峰值穿透深度）。每种方法三次初始化，每次 38 轮、每轮 48 条路径，四次内层更新。路径采样会复用物理分支。

| 策略 | 条件 | 拉屉 | 交接 | 折布 | 平均峰值负接触距 mm |
|---|---|---:|---:|---:|---:|
"""
for m in dict.fromkeys(r["method"] for r in rows):
    for c in ("nominal","bias20"):
        group=[r for r in rows if r["method"]==m and r["condition"]==c]
        cells=[n_ok([r for r in group if r["task"]==t]) for t in ("drawer","handoff","fold")]
        doc+=f'| {m} | {c} | '+ ' | '.join(cells)+f' | {mean(float(r["peak_contact_depth_mm"]) for r in group):.2f} |\n'
doc+="""
nominal 使用相机估计，bias20 在估计位置上人为加 20 mm。firm 为固定紧握，loose 为固定宽松，masked 遮蔽任务词。学习方法每格分母 12 对应 4 个摆位 × 3 个训练种子。相同场景仅提供一个有效任务，遮蔽结果不能推导开放语言理解能力。

### 逐项评分和失败归因

- **拉屉。** 左右双指分别夹牵引头和物块，牵引超过 65 mm、物块抬起；终点与目标距离 <35 mm，块体边界入屉且由屉底支撑，六维速度范数 <0.1。
- **交接。** 双爪同时接触悬空方块，接收臂随后独立持物；核查抬升、双侧夹持、重叠接触、独立运输以及终态桌面支撑、目标距离和速度。
- **折布。** 两个抓片同时夹持并抬边。末态两边均距 <32 mm，三对镜像行均距 <34 mm，远边横向漂移 <36 mm，最高点 <0.255 m。接触事件连续四次采样才计入。折布模型使用抓片约束，毫米级负接触距离仍会出现。

"""
failed=[r for r in rows if r["success"]=="0"]
for c in ("nominal","bias20"):
    g=[r for r in failed if r["condition"]==c]
    doc+=f'\n- {c}：{len(g)} 次失败中，{sum(bool(r["missing"]) for r in g)} 次缺少动作事件，{sum(r["terminal_passed"]=="False" for r in g)} 次未满足终态；两类原因可同时发生。\n'
doc+="""
## 优化与复核

| 方法 | 种子 | 首轮 → 末轮采样回报 | 末轮成功 | 末次熵 / nat | 末次 KL | 末次裁剪比例 |
|---|---:|---:|---:|---:|---:|---:|
"""
for m,s in dict.fromkeys((r["method"],r["train_seed"]) for r in epochs):
    e=[r for r in epochs if (r["method"],r["train_seed"])==(m,s)]
    u=next(r for r in reversed(updates) if (r["method"],r["train_seed"])==(m,s))
    doc+=f'| {m} | {s} | {float(e[0]["reward"]):.3f} → {float(e[-1]["reward"]):.3f} | {float(e[-1]["success_rate"]):.1%} | {float(u["entropy"]):.3f} | {float(u["exact_kl"]):.5f} | {float(u["clip_fraction"]):.3f} |\n'
doc+="""
[逐轮采样与耗时](tabletop/epochs.csv) · [每次更新的损失、KL、熵、梯度范数](tabletop/optimizer.csv) · [16,416 条训练采样](tabletop/sampled-episodes.jsonl.gz) · [288 条新评测](tabletop/fresh-eval.csv) · [实际开度、力、阶段位置与终态](tabletop/rollout-traces.jsonl.gz) · [源码及权重哈希、时间与环境](tabletop/manifest.json)

## 缩减夹具的独立对照

以下数值来自重新运行低维接触夹具。每种方法三个训练种子，各用 8,192 个环境步；每个权重共享 96 个配对测试条件。直接 PPO、KL 早停、参考动作残差、冻结 BC 特征的 PCA token、仿真阶段路由各自保留参数和逐 512 步日志。

| 方法 | 种子17 | 种子29 | 种子43 |
|---|---:|---:|---:|
"""
proxy=read(root/"proxy/bimanual/episodes.csv")
for m in ("ppo","ppo_kl","residual_ppo","rl_token","mars"):
    doc+="| "+m+" | "+" | ".join(n_ok([r for r in proxy if r["method"]==m and r["train_seed"]==s]) for s in ("17","29","43"))+" |\n"
doc+="""
[夹具逐回合结果](proxy/bimanual/episodes.csv) · [夹具训练配置、曲线及权重](proxy/bimanual/) · [完整任务执行与评分代码](../../openarmx_project/tabletop/run.py)

### 从仓库根目录复现

```sh
export OPENBLAS_NUM_THREADS=1 MUJOCO_GL=egl
python -m manipulation_lab.run bimanual --output results/audit_v2/proxy
python -m openarmx_project.tabletop.training_audit --workers 3
python scripts/training_report.py
```

ROS 2 软件回路的既有测试见 [DDS 日志](../../logs/tabletop-ros.jsonl)。本轮物理评测直接调用仿真伺服。本轮没有真机试次。
"""
(root/"README.md").write_text(doc)
