"""Physical-task sections built from episode logs. No manually entered success rates."""

import csv
from html import escape
from pathlib import Path
from statistics import mean


def read(name):
    with Path(name).open() as f:
        return list(csv.DictReader(f))


def select(rows, **criteria):
    return [r for r in rows if all(r[k] == str(v) for k, v in criteria.items())]


def ratio(rows):
    return f"{sum(int(float(r['success'])) for r in rows)}/{len(rows)}"


def table(head, rows):
    return (
        "<div class='scroll'><table><thead><tr>"
        + "".join(f"<th>{escape(str(h))}</th>" for h in head)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row) + "</tr>"
            for row in rows
        )
        + "</tbody></table></div>"
    )


def link(url, title):
    return f'<a href="{url}">{title}</a>'


def arm_section():
    root = "results/tabletop/"
    provenance = read(root + "episodes.csv")
    language = read(root + "language.csv")
    solver = read(root + "compliance.csv")
    names = {
        "drawer": "双指拉屉并收纳",
        "handoff": "悬空交接并放置",
        "fold": "柔性方巾对折",
    }
    videos = []
    performance = []
    sensitivity = []
    for task, title in names.items():
        data = select(provenance, task=task)
        lang = select(language, task=task)
        performance.append(
            [
                title,
                *[ratio(select(data, disabled=v)) for v in ("none", "left", "right")],
                ratio([r for r in lang if r["instruction"] != "遮蔽指令"]),
                ratio(select(lang, instruction="遮蔽指令")),
            ]
        )
        patch = "raised_tabs" if task == "fold" else "stiff"
        for profile in ("standard", patch):
            sub = select(solver, task=task, profile=profile)
            worst = max(sub, key=lambda r: float(r["peak_contact_depth_mm"]))
            sensitivity.append(
                [
                    title,
                    profile,
                    ratio(sub),
                    worst["peak_contact_depth_mm"],
                    worst["worst_stage"],
                    worst["worst_pair"],
                ]
            )
        videos.append(
            f'<figure><video controls preload="metadata" width="100%" src="{root}refined/{task}.mp4"></video><figcaption>{title} · {link(root + "refined/" + task + ".json", "阶段与坐标")}</figcaption></figure>'
        )
    scores = read(root + "grasp_rl/scores.csv")
    rl = []
    for method in dict.fromkeys(r["method"] for r in scores):
        sub = select(scores, method=method)
        rl.append(
            [
                method,
                *[ratio(select(sub, task=t)) for t in names],
                ratio(sub),
                f"{mean(float(r['peak_contact_depth_mm']) for r in sub):.2f}",
            ]
        )
    cal = read(root + "calibration/scores.csv")
    return f"""<section><h2>OpenArmX · 双臂任务现场</h2><p>两条七关节运动链分别执行阻尼最小二乘逆解，由位置伺服驱动；每侧另有两个运动指节。采用厂商 V10 骨架和惯量、近似碰撞体、正常重力与手臂重力补偿。以下视频为同一回合的全景与工作面近景。</p>
    {"".join(videos)}
    <h3>任务成功需要哪些物理事件</h3><ul>
    <li>抽屉：左夹爪两指同时接触牵引头并拉出超过 65 mm；右夹爪夹起自由方块，放入被动滑轨上的托盘。终态核查方块由屉底支撑、边界在屉内、速度足够低。结束时抽屉保持打开。</li>
    <li>交接：给予臂和接收臂同时双指接触悬空物块，再由接收臂独立持物运输，最后放到目标区且由桌面支撑。</li>
    <li>对折：7×7 可变形网格具有自接触，两手各夹一只模拟缝制抓片。检测到双指接触后建立角点抓持约束，张指即解除。落布后按整条边、三对镜像点行、远边漂移和最高点验收。演示为带抓片的一次对折。</li></ul>
    {table(["任务", "双臂脚本", "冻结左臂", "冻结右臂", "RGB＋指令模仿", "遮蔽指令"], performance)}
    <p>脚本和冻结对照用种子 0–7；图像策略用独立种子 910–917。每次只改变一个摆位坐标，8/8 的 Wilson 95% 区间约为 68%–100%。行为克隆从 32 个摆位的三种脚本学习阶段目标与终止位，输入为俯视 RGB 颜色质心、受控任务词和阶段时钟；轨迹执行通过关节位置闭环。每个场景只支持对应指令，尚未测量同场景歧义指令或自然语言泛化。</p>
    <h3>接触误差的来源与修正</h3>{table(["任务", "接触配置", "通过", "最大负接触距 / mm", "阶段", "碰撞对"], sensitivity)}
    <p>每 8 ms 采样一次求解器接触距离。对照保持动作、摆位和评分固定，提高接触刚度；对折版本还将抓片提高 13 mm。折布仍存在毫米级负接触距。连杆采用简化胶囊体，连杆间没有完整自碰撞校验。</p>
    <h3>夹持与搬运两个阶段的 PPO</h3><p>固定相同的到达与放置路径，策略在接触前、接触后各选择一次指节目标间隙（1、7、14 mm）。第二次动作可观察两手指垫法向力总和。每个初态的九条动作分支均独立跑完整物理过程。6 个训练摆位、8 个独立测试摆位、三种任务共 378 条轨迹。训练通过缓存复用确定性转移，回报为成功值减去 0.012 倍最大负接触距（mm）。三种子共享测试摆位。</p>
    {table(["策略", "抽屉", "交接", "对折", "合计", "平均峰值接触深度 / mm"], rl)}
    <p>pca_token 为训练集表征的五维 PCA 压缩，routed_token 增加阶段专用策略头。三种学习方法均未超过强固定夹持基线，说服力来自对照和可复跑性。学习范围仅为两个夹持决策，任务路径仍由逆解和阶段控制器提供。</p>
    <h3>标定偏差的反事实测试</h3><p>给不同相机工位注入固定 ±24 mm 横向偏差，同一批策略分别在偏差和清洁条件下执行。每回合只选择一次位置补偿。</p>
    {table(["方法", "存在训练偏差", "相机已校准"], [[m, ratio(select(cal, method=m, condition="shifted")), ratio(select(cal, method=m, condition="clean"))] for m in ("uncorrected", "grid_calibration", "blind_ppo", "task_ppo")])}
    <p>补偿策略依赖偏差稳定这一前提。若不感知标定状态，始终施加补偿会降低已经校准工位的成功率。</p>
    <p>本地 ROS 2 Humble 上，模仿策略经 18 关节 DDS 指令与反馈运行全部三项任务，共 2,800 次往返。执行后另行加载阶段策略权重，在三个新建物理实例中重跑。厂商控制器、CAN、真机碰撞与客户工位尚待联调。</p>
    <p>{link(root + "episodes.csv", "冻结对照")} · {link(root + "language.csv", "指令消融")} · {link(root + "compliance.csv", "接触诊断")} · {link(root + "grasp_rl/physics.csv", "物理轨迹分支")} · {link(root + "grasp_rl/scores.csv", "两阶段 PPO 评测")} · {link(root + "calibration/scores.csv", "标定评测")} · {link("logs/tabletop-ros.jsonl", "ROS 日志")} · {link("logs/tabletop-audit.json", "复验结果")}</p></section>"""

if __name__ == "__main__":
    Path("report.html").write_text("""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>OpenArmX · 双臂操作实验报告</title><style>body{font:16px/1.65 system-ui;color:#203547;max-width:1100px;margin:36px auto;padding:0 18px}video{max-width:740px}.scroll{overflow:auto}table{border-collapse:collapse}td,th{padding:6px 12px;border-bottom:1px solid #ccc;text-align:left}figure{margin:16px 0}a{color:#175780}</style><h1>Aitachi MultiArm 实验报告</h1><p><a href="results/audit_v2/README.md">训练与复验明细（逐次更新、负例及新摆位）</a></p>"""+arm_section()+"</html>")
