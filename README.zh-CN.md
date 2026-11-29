# Aitachi MultiArm｜语言条件双臂操作

[研发状态与工位验收：独立初态、阈值敏感性和企业案例](results/acceptance-audit/README.md)

[训练复核：逐次优化、独立摆位、失败原因与动作下发记录](results/audit_v2/README.md)

[English](README.md) · [实验报告](report.html) · [复验记录](logs/tabletop-audit.json)

本项目在 OpenArmX V10 运动链上验证两个问题：双臂能否根据图像和任务指令完成不同操作？接触之后，依据夹爪受力调整开度能否提升成功率？在三个 MuJoCo 任务的留出摆位上，视觉语言动作基线完成 **23/24** 次；夹持 PPO 与最强固定开度基线持平。

## 操作视频

点击 GIF 可打开对应的 15 秒原始 MP4。用户提供的三段视频展示任务动作。与评测日志对应的 MuJoCo 回放单独列在任务表中；所提供的视频没有配套的策略输出或关节时序日志。

| 抽屉收纳 · 侧视 | 抽屉收纳 · 正面近景 | 双臂叠毛巾 · 俯视 |
|:---:|:---:|:---:|
| [![侧面观察开屉与收纳](media/drawer/side.gif)](media/drawer/side.mp4) | [![正面观察夹爪将方块放入抽屉](media/drawer/front.gif)](media/drawer/front.mp4) | [![双臂配合翻折毛巾](media/fold/overhead.gif)](media/fold/overhead.mp4) |

| 仿真任务 | 必须观察到的物理事件 | 回放 |
|---|---|---|
| 拉开抽屉并收纳方块 | 左夹爪双指夹牵引头，抽屉打开超过 65 mm；右夹爪放入自由方块，屉底承重且物块边界完全入屉 | [收纳](results/tabletop/refined/drawer.mp4) |
| 空中交接 | 给予臂先举起物体，两爪同时接触，再由接收臂独立搬运至目标区并释放 | [交接](results/tabletop/refined/handoff.mp4) |
| 柔性方巾对折一次 | 两臂夹住 7×7 柔性网格同一边的抓片；双指接触后建立角点约束，张爪解除。评分检查边沿、多行镜像点和高度 | [对折](results/tabletop/refined/fold.mp4) |

## VLA 与运动控制

固定俯视相机从 RGB 图像提取物体颜色质心。学习策略接收质心位置、受控任务词和阶段索引，输出双臂笛卡尔位置、两个夹爪开度以及结束信号。每种任务从 32 个摆位的脚本示教拟合岭回归动作头。阻尼最小二乘逆解将动作转换为关节目标，由位置伺服驱动 14 个臂关节与 4 个指节；物理步长为 2 ms。这个基础 VLA 便于检查每一阶段的输出，词表与阶段时钟固定，尚未验证开放指令和预训练视觉语言骨干。[策略](openarmx_project/tabletop/language.py) · [感知](openarmx_project/tabletop/vision.py) · [执行与评分](openarmx_project/tabletop/run.py)

| 策略 | 收纳 | 交接 | 对折 |
|---|---:|---:|---:|
| 脚本教师 | 8/8 | 8/8 | 8/8 |
| 分别冻结左臂或右臂 | 0/8 | 0/8 | 0/8 |
| RGB＋任务指令 | 7/8 | 8/8 | 8/8 |
| 推理时遮蔽指令 | 0/8 | 0/8 | 0/8 |

语言评测使用留出种子 910–917，每个场景只有一种有效任务，摆位沿一个坐标轴变化。指令消融衡量该协议中的任务词依赖。[逐回合结果](results/tabletop/language.csv) · [单臂冻结对照](results/tabletop/episodes.csv)

## 强化学习与算法对照

固定到达和放置路径，策略在夹持前、接触后各从 **1、7、14 mm** 三种指节开度中选择一次，第二次决策读取两侧指垫法向力。回报为任务成功值减去峰值负接触距的惩罚，每毫米扣 0.012。每个初态的九条动作分支均独立跑完整物理过程。三任务、六个训练摆位、八个测试摆位共 **378 条轨迹**；PPO 训练复用确定性转移缓存。[训练实现](openarmx_project/tabletop/grasp_rl.py) · [原始轨迹评分](results/tabletop/grasp_rl/physics.csv)

| 夹持策略 | 留出评测成功数 |
|---|---:|
| 固定紧握／中等／宽松 | 23/24 · 16/24 · 0/24 |
| 离散 PPO | 69/72 |
| PPO＋五维 PCA 表征压缩 | 69/72 |
| 压缩表征＋按阶段选择策略头 | 69/72 |

三种学习方案各用三个训练种子，复用同一组 24 个测试条件。结果支持固定紧握已经足以覆盖这批测试。RL Token 与 MARS 在此对应表征压缩和阶段路由的机制消融。另一个反事实实验显示，面对重复的 ±24 mm 标定偏差，任务条件 PPO 达到 69/72；相机恢复正确标定后继续补偿，降至 24/72。[夹持对照](results/tabletop/grasp_rl/scores.csv) · [标定实验](results/tabletop/calibration/scores.csv)

## 运行与复现

在 Linux 上使用 Python 3.10、FFmpeg/ffprobe。相机渲染需要可用的 EGL 驱动。以下命令在仓库根目录运行。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1
python -m openarmx_project.tabletop.language --instruction '左手把物块递给右手' --seed 910
python -m openarmx_project.tabletop.audit
```

复验程序将保存的策略权重加载到新的仿真实例，检查回合覆盖范围，并比对实际夹持决策。重新训练及生成报告的命令如下，会重新写入对应结果。

```bash
python -m openarmx_project.tabletop.language
python -m openarmx_project.tabletop.grasp_rl --workers 2
python -m openarmx_project.tabletop.calibration --workers 2
python scripts/build_report.py
```

## ROS 2 与工位落地

在解释器可导入 ROS 2 Humble 软件包的环境下，策略节点通过 DDS 下发 18 关节轨迹，MuJoCo 伺服节点执行并回传关节状态。抽屉、交接和对折分别验证 **800、1,200、800 次**命令与反馈往返。[节点实现](openarmx_project/tabletop/ros.py) · [运行日志](logs/tabletop-ros.jsonl)

```bash
source /opt/ros/humble/setup.bash
ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=92 python -m openarmx_project.tabletop.ros
```

实物工位仍需完成相机外参、夹爪零点及力限标定、整臂自碰撞检查、CAN 与 ros2_control 时序核验，并采集重复执行记录。接触参数修订后，三个任务的最大采样负接触距分别为 **0.65、0.85、3.31 mm**。布料抓片与约束也需要在真实材料上单独验证。[接触诊断](results/tabletop/compliance.csv) · [厂商运控](https://github.com/openarmx/openarmx_ros2)

主项目在 [openarmx_project/tabletop](openarmx_project/tabletop)。早期滑块与铰链代理实验的算法在 [manipulation_lab](manipulation_lab)，权重与记录在 [results/bimanual](results/bimanual)。骨架衍生自 [OpenArmX Description](https://github.com/openarmx/openarmx_description)，附[上游许可](openarmx_project/tabletop/V10-LICENSE)。
