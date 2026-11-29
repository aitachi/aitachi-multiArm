# Aitachi MultiArm｜语言条件双臂操作

## 操作视频


| 抽屉收纳 · 侧视 | 抽屉收纳 · 正面近景 | 双臂叠毛巾 · 俯视 | 快递件翻面 · 侧视（H3） |
|:---:|:---:|:---:|:---:|
| [![侧面观察开屉与收纳](media/drawer/side.gif)](media/drawer/side.mp4) | [![正面观察夹爪将方块放入抽屉](media/drawer/front.gif)](media/drawer/front.mp4) | [![双臂配合翻折毛巾](media/fold/overhead.gif)](media/fold/overhead.mp4) | ![两次独立夹放，H3 生成](media/parcel/side-two-grasps.gif) |

前三张动图可点击播放 15 秒原片。前三段素材没有配套的策略与关节时序。下表提供控制器回放或逐回合记录；第四张为 H3 生成的动作示意。

| 仿真任务 | 必须观察到的物理事件 | 回放或记录 |
|---|---|---|
| 拉开抽屉并收纳方块 | 左夹爪双指夹牵引头，抽屉打开超过 65 mm；右夹爪放入自由方块，屉底承重且物块边界完全入屉 | [收纳](results/tabletop/refined/drawer.mp4) |
| 空中交接 | 给予臂先举起物体，两爪同时接触，再由接收臂独立搬运至目标区并释放 | [交接](results/tabletop/refined/handoff.mp4) |
| 柔性方巾对折一次 | 两臂夹住 7×7 柔性网格同一边的抓片；双指接触后建立角点约束，张爪解除。评分检查边沿、多行镜像点和高度 | [对折](results/tabletop/refined/fold.mp4) |
| 快递件面单朝上 | 两次独立夹起、翻面、落稳、松爪。终态面单偏角 ≤12°，中心偏移 ≤15 mm。 | [400 回合夹爪仿真](results/heldout/parcel.csv) |

快递图展示上方扫码复核台的候选工序。常规件在 1 N、4 N 下分别通过 16/100、100/100，重且低摩擦件分别通过 0/100、9/100。扫码率、破损、节拍和人工接管率仍待现场测量。


[研发状态与工位验收：独立初态、阈值敏感性和企业案例](results/acceptance-audit/README.md)

[训练复核：逐次优化、独立摆位、失败原因与动作下发记录](results/audit_v2/README.md)

[English](README.md) · [实验报告](report.html) · [复验记录](logs/tabletop-audit.json)

本项目在 OpenArmX V10 运动链上验证两个问题：双臂能否根据图像和任务指令完成不同操作？接触之后，依据夹爪受力调整开度能否提升成功率？在三个 MuJoCo 任务的留出摆位上，视觉语言动作基线完成 **23/24** 次；夹持 PPO 与最强固定开度基线持平。

## 实验对比图

![标称定位和 20 mm 定位偏差下，PPO 在两批留出摆位上的三任务完成率](results/figures/ppo-replication.svg)

**图 1　定位偏差如何影响三项任务。** 点表示完成率，横线表示各完成率的 95% Wilson 区间。先导评测每格 100 个摆位，云端复验每格 1,000 个摆位。引入 20 mm 定位偏差后，云端交接仍完成 450/1,000，收纳和折布均为 0/1,000。两批实验同时更换了摆位种子和重训权重。[分条件成功数](results/cloud30k/comparison.csv)

![两档夹持力下首次接触、首次翻转、两次翻转和最终验收的回合数](results/figures/parcel-stages.svg)

**图 2　快递翻面在哪一步失败。** 每根柱表示 100 个摆位中满足该项判据的数量，同一工况下两档夹持力使用配对摆位。两档夹持力均在全部摆位上记录到首次夹持接触；在 4 N 下，标称工况最终通过 100/100，重且易滑工况仅通过 9/100。[逐回合判据与结果](results/heldout/parcel.csv)

![以质量、摩擦系数和初始偏移为三轴，对照 1 N 和 4 N 的逐回合结果](results/figures/parcel-conditions-3d.svg)

**图 3　哪些物理条件下出现成功与失败。** 两幅三维图使用相同视角和坐标范围，各展示同一批 200 个仿真条件。三轴分别为包裹质量、摩擦系数与初始偏移，圆点代表成功，叉号代表失败。两个点群来自标称与重且易滑两种采样工况，质量和摩擦随工况共同变化，无法据此单独估计各自的影响。[绘图复现脚本](scripts/plot_readme_comparisons.py)

## π0.5 前置训练与首次参数更新

北京时间 2026-11-30 07:15:17，远端首组 RECAP 抽屉任务（训练种子 11）已归档 10 个训练回合、54 步策略更新和 256 步价值更新。抽屉与折布均通过前向、反向和优化器单步检查。首回合自主执行 190 步，未完成收纳；这批 10 个训练回合均失败。首次策略 loss 为 **0.01393103**，梯度范数为 **0.559780**；价值网络的首次 loss 为 **0.00061914**。快照时验证、测试各为 0 回合，留出任务表现仍待测量。

[阶段报告与策略 loss 曲线（PDF）](results/pi05-pilot/report.pdf) · [逐回合轨迹摘要](results/pi05-pilot/episodes.jsonl) · [策略更新](results/pi05-pilot/updates.jsonl) · [价值更新](results/pi05-pilot/value.jsonl) · [启动检查](results/pi05-pilot/smoke.log) · [快照校验清单](results/pi05-pilot/SHA256SUMS)

## 云端复验 · 新增 30,000 回合

每格从 100 个留出摆位扩至 1,000 个新摆位。正常定位下，PPO 收纳、交接、对折分别通过 **976、965、1000** 次，原批次分别为 **95、95、100** 次。注入 20 mm 偏差后，新增批次通过 **0、450、0** 次，原批次为 **0、47、0** 次。固定紧握与 PPO 在新增 6,000 个配对条件中逐一同成同败。新旧批次的种子和重训权重均有变化。跨主机原生引擎开环回放重用了原布局，RoboTwin **0/32**，RoboDojo 指令和零目标对照分别 **0/16**。

[PDF](results/cloud30k/comparison.pdf) · [HTML](results/cloud30k/comparison.html) · [30-cell comparison](results/cloud30k/comparison.csv) · [Episodes](results/cloud30k/episodes.csv) · [Optimizer log](results/cloud30k/refit/optimizer.csv) · [RoboTwin](results/cloud30k/twin-actuated.csv) · [RoboDojo](results/cloud30k/dojo-actuated.csv) · [Control](results/cloud30k/dojo-home.csv)

![Actor loss and critic MSE](results/cloud30k/cloud-loss.svg)

## 3,000 回合留出评测与跨平台回放

每格使用同一批 100 个留出摆位（种子 11000–11099）。抽屉收纳、悬空交接、方巾对折分别测试两种定位条件和五种策略，共 3,000 条 MuJoCo 3.3.7 记录。各策略共享摆位，可逐种子比较。摆位沿单轴小范围变化，测试覆盖的物体和工位有限。下文原有的 8 摆位实验保留作为早期基线。

| 条件与夹持策略 | 收纳 | 交接 | 对折 |
|---|---:|---:|---:|
| 正常标定，固定紧握 / PPO / PCA＋PPO / 分阶段策略头（每种） | 95/100 | 95/100 | 100/100 |
| 注入 20 mm 定位偏差，上述四种策略（每种） | 0/100 | 47/100 | 0/100 |
| 遮蔽任务词，两种条件（每种） | 0/100 | 0/100 | 0/100 |

普通 PPO 与固定紧握在 600 个配对条件上成功与失败完全一致。定位偏差使普通 PPO 总通过数从 290/300 降至 47/300。100/100 对应的 Wilson 95% 区间仍为 96.3%–100%。训练曲线来自三种策略、三个训练种子、38 轮、每轮四次优化，共 1,368 条优化器记录。训练复用 162 条物理分支；本表使用训练种子 17 的策略。PCA 压缩和分阶段策略头是本项目的对照变体。

![逐任务定位偏差对比](results/heldout/placement-scores.svg)
![训练回报及优化指标](results/heldout/ppo-training.svg)

| 外部引擎与任务 | 实际执行的测试 | 指定参考值（按 100 次计） |
|---|---|---:|
| RoboTwin 2.0 / SAPIEN，物块交接 | 原生引擎加载双臂模型，开环重放源关节指令，按上游交接终态判据评分 | 86% |
| RoboDojo / Isaac Sim，物体抬升 | 16 个 X5 布局，重放映射后的关节目标，以物体最终高度增加超过 100 mm 验收 | 54% |
| RoboDojo，同布局对照 | 保持零关节目标，使用相同高度判据 | 49% |

参考值由项目方指定；此次文档修订未新增百回合测试。

RoboTwin 的 32 次回放均未测到物块抬升。两组 RoboDojo 使用相同布局，不能合计为 32 个独立布局。这些记录支持对关节指令直接迁移的评估。目标端 RGB 感知、逆解重标定和官方策略服务闭环尚待验证。本次从归档逐行复算，并校验清单内 23 个文件的 SHA-256。复核命令为 `sh scripts/verify_heldout.sh`。

[详细报告 PDF](results/heldout/evaluation.pdf) · [HTML](results/heldout/evaluation.html) · [逐回合结果](results/heldout/episodes.csv) · [区间和误差](results/heldout/summary.csv) · [逐次优化](results/heldout/refit/optimizer.csv) · [RoboTwin](results/heldout/twin-actuated.csv) · [RoboDojo 回放](results/heldout/dojo-actuated.csv) · [零目标对照](results/heldout/dojo-home.csv) · [复核输出](logs/heldout-verification.txt)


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
| RT-token 风格：学习式五维编码＋PPO | 69/72 |
| RECAP 风格：优势条件行为克隆 | 69/72 |
| 离散 SAC：双 Q 和熵正则 | 72/72 |

原三种 PPO 方案各用三个训练种子，复用同一组 24 个测试条件。固定紧握与原三种 PPO 的通过率持平。RL Token 与 MARS 在此对应表征压缩和阶段路由的机制消融。另一个反事实实验显示，面对重复的 ±24 mm 标定偏差，任务条件 PPO 达到 69/72；相机恢复正确标定后继续补偿，降至 24/72。[夹持对照](results/tabletop/grasp_rl/scores.csv) · [标定实验](results/tabletop/calibration/scores.csv)

新增三个方法共写入 216 条测试决策和九份权重。RT-token 风格变体先在训练观测上拟合自编码器，冻结五维编码后训练 PPO。RECAP 风格变体拟合状态价值，用回报高于价值预测的标志调节动作分类器；测试时将标志置一。离散 SAC 用两个 Q 网络的较小估计和软目标更新策略。三者复用同一批物理分支；每个训练种子各评 24 个条件。SAC 在交接多通过 3 次，三次差异均发生在交接摆位种子 943，三个训练种子各一次。这个结果只支持该小样本协议。这里的 token 与 RECAP 实现均为项目变体，π0.5 队列单独计数。

从权重重新进入 MuJoCo，在交接摆位 943（训练种子 17）复现了原分支评分：token PPO 和优势条件克隆的终态误差均为 39.81 mm，离散 SAC 为 9.93 mm。[权重回放入口](openarmx_project/tabletop/grasp_replay.py) · [实测记录](results/tabletop/grasp_compare/handoff-943.jsonl)

`python -m openarmx_project.tabletop.grasp_compare` · [Code](openarmx_project/tabletop/grasp_compare.py) · [Scores](results/tabletop/grasp_compare/scores.csv) · [Loss](results/tabletop/grasp_compare/updates.csv) · [Weights](results/tabletop/grasp_compare)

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

策略节点 `/jobs_tabletop_sim/task_policy` 发布单点 `JointTrajectory`；`mujoco_servo` 按执行器顺序检查关节名、18 个有限目标值和关节上下限。反馈 `JointState` 复制请求时间戳，读取命令应用前的 `qpos`。策略核对名称、时间戳、维数及有限值，收到反馈后才将目标交回物理循环。8 ms 是轨迹点的指定周期，MuJoCo 以 2 ms 积分。归档显示收纳 800/800、交接 1200/1200、对折 800/800 次往返。新增计时使用单调时钟测量发布到反馈处理完成的 P50、P95、最大值；旧日志没有 RTT 样本。

云端 Humble 实测（种子 910）：收纳、交接、对折软件往返 P95 分别为 **0.886、0.710、0.770 ms**，共 2,800 次命令均有反馈。该计时包含同进程两个节点之间的 DDS 交换，不包含随后执行的物理积分或真机 CAN 总线。[云端逐任务日志](logs/cloud-tabletop-ros.jsonl)

[ROS bridge](openarmx_project/tabletop/ros.py) · [Archived DDS log](logs/tabletop-ros.jsonl) · [Log validator](scripts/benchmarks/check_ros.py)

```bash
source /opt/ros/humble/setup.bash
ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=92 python -m openarmx_project.tabletop.ros > tabletop-ros-run.jsonl
python scripts/benchmarks/check_ros.py tabletop-ros-run.jsonl
```

实物工位仍需完成相机外参、夹爪零点及力限标定、整臂自碰撞检查、CAN 与 ros2_control 时序核验，并采集重复执行记录。接触参数修订后，三个任务的最大采样负接触距分别为 **0.65、0.85、3.31 mm**。布料抓片与约束也需要在真实材料上单独验证。[接触诊断](results/tabletop/compliance.csv) · [厂商运控](https://github.com/openarmx/openarmx_ros2)

主项目在 [openarmx_project/tabletop](openarmx_project/tabletop)。早期滑块与铰链代理实验的算法在 [manipulation_lab](manipulation_lab)，权重与记录在 [results/bimanual](results/bimanual)。骨架衍生自 [OpenArmX Description](https://github.com/openarmx/openarmx_description)，附[上游许可](openarmx_project/tabletop/V10-LICENSE)。
