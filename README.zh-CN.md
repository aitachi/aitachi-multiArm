# Aitachi MultiArm｜语言条件双臂操作

## 同一场景内的交接与入屉

左手把一个自由方块递给右手，随后打开抽屉；右手把刚接到的同一方块放入托盘。全程使用同一个 MuJoCo 模型和物体。下图取自种子 910 的实际仿真快照，依次为接收手抓空、重新夹持、拉开抽屉和释放后撤。

![种子 910 的四个仿真状态](media/harness/workcell.png)

**执行流程。** 受控指令解析产生物体、给出手、接收手和目的地。相机颜色质心估计方块位置，已有笛卡尔 VLA 预测交接目标，阻尼逆运动学生成关节目标，OpenArmX V10 的左右位置控制话题送达 MuJoCo。接收探测后读取两侧指垫接触，只有两手均夹住方块才允许给出手释放。接收手抓空且左手仍持物时，恢复工具按方块的仿真位姿重新对准。入屉阶段使用抽屉和方块实测状态生成目标。验收检查轨道拉开超过 65 mm、托盘支撑、旋转后方块的投影完全位于盘内、速度低于阈值和接收手释放。

![交接、探测、恢复、入屉的矢量流程图](media/harness/workflow.svg)

**知识图谱。** 下面是代码中的实体和关系。SQLite 保存运行、尝试和验收后的修复经验；阶段快照还保存 MuJoCo 积分状态、逆运动学状态与关节目标。运行 ID 文件锁防止同一任务重复执行，仿真执行期间释放数据库写锁。重启按阶段顺序读取快照，跳过已完成的物理步。非有限模型输出停止当前调用；通信中断可续跑，物理验收失败则在新的快照目录重建场景。systemd watchdog 监测监督进程自身。

![运行、技能、物体、接触、模型、经验和快照的关系图](media/harness/knowledge.svg)

按下方 ROS 2 章节下载固定版控制器 YAML 后，在仓库根目录运行。移除 `--inject-receiver-miss` 即可执行正常回合。相同数据库中换一个运行 ID 可复用已验收的修复经验。普通技能序列仍分别初始化场景，连续世界目前支持这里的交接入屉组合。

```bash
source /opt/ros/humble/setup.bash
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=97 MUJOCO_GL=egl
python -m openarmx_project.harness '左手把方块递给右手，再把它放进抽屉' \
  --run-id transfer-demo --memory workcell.sqlite \
  --controller-yaml /tmp/openarmx-v10.yaml --seed 910 --inject-receiver-miss
```

| 验证 | 实测结果 |
|---|---|
| 连续任务 | 种子 910–912，各跑正常、抓空修复、读取经验三种条件；9/9 通过，发送及反馈各 13,200 次 |
| 原有任务回归 | 抽屉、交接、对折各 3 个种子；9/9 通过，反馈 8,400 次 |
| 单元、物理故障与恢复 | 49 项通过。包括轨道卡死、释放时滑脱、NaN、指代不清、同运行互斥，以及三个阶段中断后的恢复 |
| 监督进程停滞 | 临时用户服务中向监督进程发送 SIGSTOP；watchdog 触发重启，数据库记录 interrupted → accepted |

[Continuous episodes](logs/workcell-episodes.jsonl) · [Regression](logs/workcell-regression.jsonl) · [Tests](logs/workcell-tests.txt) · [Watchdog](logs/workcell-watchdog.json) · [Watchdog test runner](scripts/check_harness_watchdog.py)

## 操作视频


| 抽屉收纳 · 侧视 | 抽屉收纳 · 正面近景 | 双臂叠毛巾 · 俯视 | 快递件翻面 · 侧视（H3） |
|:---:|:---:|:---:|:---:|
| [![侧面观察开屉与收纳](media/drawer/side.gif)](media/drawer/side.mp4) | [![正面观察夹爪将方块放入抽屉](media/drawer/front.gif)](media/drawer/front.mp4) | [![双臂配合翻折毛巾](media/fold/overhead.gif)](media/fold/overhead.mp4) | ![两次独立夹放，H3 生成](media/parcel/side-two-grasps.gif) |

前三张动图可点击播放 15 秒原片。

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

### OpenArmX V10 双臂位置控制仿真

在仓库根目录运行。使用兼容 Humble 的 Python 3.10 环境，安装项目 requirements、PyYAML，以及 ROS 的 rclpy、std_msgs 和 sensor_msgs。适配器校验上游固定版本 YAML 的摘要，并从中读取左右臂的关节顺序。

```bash
source /opt/ros/humble/setup.bash
curl -fL 'https://raw.githubusercontent.com/openarmx/openarmx_ros2/bc45d1a6c8e0474e0530a7ba924ae14c2b43cc5a/openarmx_bringup/config/v10_controllers/openarmx_v10_bimanual_controllers.yaml' -o /tmp/openarmx-v10.yaml
ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=97 MUJOCO_GL=egl python -m openarmx_project.tabletop.v10_ros /tmp/openarmx-v10.yaml
```

话题位于 `/jobs_tabletop_sim` 命名空间。策略向 `left_forward_position_controller/commands` 和 `right_forward_position_controller/commands` 分别发送 `std_msgs/msg/Float64MultiArray`，每条含七个臂关节角（rad）和一个手指位移（m）。MuJoCo 伺服节点将位移同步给同侧第二根手指，在下一次物理步进前通过 `joint_states` 回传 18 个实测位置（sensor_msgs/msg/JointState）。可在另一终端加载 Humble 并设置相同的 ROS_DOMAIN_ID 和 ROS_LOCALHOST_ONLY，运行 `ros2 topic list -t` 查看接口。

种子 910 下，抽屉、交接和对折各通过一次任务验收，分别完成 800、1,200、800 对双臂指令，每对收到一条状态反馈。本次验证覆盖上游位置话题、关节映射和 MuJoCo 执行链路；厂商 controller_manager、MoveIt 和 CAN 驱动未参与。 [适配器](openarmx_project/tabletop/v10_ros.py) · [逐任务记录](logs/tabletop-v10-ros.jsonl)

### 支持断点恢复的双臂仿真 Harness

路由器识别三个技能名（`drawer`、`handoff`、`fold`）及登记的中英文短语，将“先抽屉收纳，然后双臂交接，再折毛巾”解析成有序计划。登记短语直接匹配；其他子句按字符二元组检索示例，最高分过低或与第二类分差过小时，在执行前拒识。SQLite 按运行 ID 保存原始指令、种子、计划和已验收的观测。每步循环从 memory 取回 context，生成包含历史、下一技能和策略指令的结构化 prompt，再由仿真工具调用已有策略和 V10 ROS 桥。只有任务通过且指令、反馈计数一致时才写入完成检查点。

三个单任务基准技能分别使用独立的 MuJoCo 场景。重启后从首个未完成技能开始；中途退出的技能会从该回合起点重跑。多个仿真实例并行时请分别设置 ROS_DOMAIN_ID。在仓库根目录按上节下载控制器 YAML 后，可运行以下命令。

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=97 ROS_LOCALHOST_ONLY=1 MUJOCO_GL=egl
python -m openarmx_project.harness '先抽屉收纳，然后双臂交接，再折毛巾' --run-id workcell-1 --memory workcell.sqlite --controller-yaml /tmp/openarmx-v10.yaml --max-steps 1
python -m openarmx_project.harness --run-id workcell-1 --memory workcell.sqlite --controller-yaml /tmp/openarmx-v10.yaml
python -m unittest discover -s tests -v
python scripts/evaluate_harness.py
```

[Harness](openarmx_project/harness) · [JSONL](logs/tabletop-harness-resume.jsonl)

**技能如何驱动 VLA。** 三个技能组合了 22 种阶段工具。抽屉技能调用 9 次，交接 14 次，对折 9 次。各工具复用现有笛卡尔策略头，输入当前阶段、技能的标准策略指令和相机估计位置，输出左右臂目标位姿与夹爪开度，再经逆运动学和 V10 ROS 桥执行。同一技能的全部阶段共用物理场景。每次验收保存工具顺序、匹配的 memory ID、跟踪偏差峰值、接触事件和反馈数。

**记忆与分类。** Qwen Plus 生成了 396 条中文任务示例，其中 300 条用于检索，48 条用于调参，48 条用于留出测试；调参和测试分别另加 5 条人工编写的否定或范围外指令。验证集网格搜索选出 Jaccard 相似度阈值 0.16、类别分差 0.04。留出测试中，48 条有效指令正确执行分类 45 条，5 条范围外探针全部拒绝，错误分配为 0。三条拒识均为间接表达交接的 M324、M332、M340。这些文本只用于路由，执行观测均来自仿真。[语料](openarmx_project/harness/memory.jsonl) · [分类结果](logs/tabletop-harness-classification.json)

**异常检测与恢复。** Linux 监督进程为每次尝试创建独立的仿真进程。每步默认最多尝试 3 次，整步限时 180 秒，连续 45 秒没有推理或 DDS 进度即终止（可调整 `--attempts`、`--timeout`、`--stall`）。臂关节跟踪误差超过 0.75 rad 且持续 0.25 仿真秒会触发偏离检测。崩溃、任务判据失败、反馈缺失、非有限模型输出和持续偏离均记录分类，重试时以原种子重建场景。配置错误会结束本次调用，便于先修正配置。查看检查点库旁的 `<memory>.attempts.sqlite` 中的 `attempts` 表可查步骤、次数、原因和时间。耗尽预算后任务停止，排查后可显式调高次数继续。

**自启动。** 可选的 systemd 用户服务在用户管理器启动时恢复指定任务，监督进程异常退出后自动拉起。先复制环境样例并编辑绝对路径和指令，再启用服务。需要在登录前运行时，主机须支持开机启动用户管理器，例如已开启 lingering。整机冻结时，恢复执行依赖操作系统重新可用。

```bash
mkdir -p ~/.config/systemd/user
cp deploy/aitachi-harness.env.example ~/.config/aitachi-harness.env
# Edit ~/.config/aitachi-harness.env before enabling the unit.
cp deploy/aitachi-harness.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now aitachi-harness.service
journalctl --user -u aitachi-harness.service
```

**验证。** 抽屉、交接和对折在种子 910、911、912 上各验证一次，9/9 通过，共 8,400 对指令与反馈。每种阶段工具均在三个相机坐标上对比基线策略输出。功能测试覆盖分类、提示与记忆、阶段组合、动作校验、验收、超时与崩溃、重试与断点恢复，每组至少三个用例。真实用户服务还分别验证了初次启动、强制终止监督进程后的自动恢复、以及再次启动已完成任务时跳过执行。[40 项测试](logs/tabletop-harness-tests.txt) · [九个仿真回合](logs/tabletop-harness-episodes.jsonl) · [服务恢复结果](logs/tabletop-harness-systemd.json)

实物工位仍需完成相机外参、夹爪零点及力限标定、整臂自碰撞检查、CAN 与 ros2_control 时序核验，并采集重复执行记录。接触参数修订后，三个任务的最大采样负接触距分别为 **0.65、0.85、3.31 mm**。布料抓片与约束也需要在真实材料上单独验证。[接触诊断](results/tabletop/compliance.csv) · [厂商运控](https://github.com/openarmx/openarmx_ros2)

主项目在 [openarmx_project/tabletop](openarmx_project/tabletop)。早期滑块与铰链代理实验的算法在 [manipulation_lab](manipulation_lab)，权重与记录在 [results/bimanual](results/bimanual)。骨架衍生自 [OpenArmX Description](https://github.com/openarmx/openarmx_description)，附[上游许可](openarmx_project/tabletop/V10-LICENSE)。
