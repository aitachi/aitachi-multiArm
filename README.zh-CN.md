# Aitachi MultiArm｜语言条件双臂操作

## 双臂机器人长程任务编排与异常恢复

Harness 将长程指令拆为可检查的执行阶段。抓取未达标且原臂仍持物时，恢复工具重新定位物体并对准接收臂。传输中断时可从阶段快照恢复，物理验收失败时可重置场景重试。持续场景已验证交接至收纳的任务组合，其他技能按既有方式独立初始化。

| 评测 | 测试方式 | 结果 |
| --- | --- | --- |
| Harness 长程执行 | 3 个种子配对运行正常、强制抓取失败、经验召回三种条件 | 9/9 通过，13,200 条指令均收到状态反馈 |
| 异常与重启回归 | 覆盖滑脱、轨道卡滞、无效预测、指令歧义、重复执行及重启边界 | 49 项自动化测试通过 |
| 策略稳健性 | 3 类任务 × 2 种定位条件 × 5 种策略 × 100 个留出摆位，共 3,000 回合 | PPO 常规定位 290/300（96.7%），20 mm 偏差 47/300（15.7%） |

## 任务名片

| 抽屉收纳 · 侧视 | 抽屉收纳 · 正面 | 毛巾对折 · 俯视 | 快递件翻面 · 侧视 |
|---|---|---|---|
| ![抽屉收纳侧视](media/drawer/side.gif) | ![抽屉收纳正面](media/drawer/front.gif) | ![毛巾对折俯视](media/fold/overhead.gif) | ![双臂分两次夹放，将快递件翻面](media/parcel/side-two-grasps.gif) |
| 左臂拉开抽屉，右臂将方块放入。 | 从正面观察夹爪将方块放进抽屉的动作。 | 从上方观察双臂配合，将毛巾对折。 | 两次夹起并放下快递件，调整面单朝向。 |

按任务报告回合数和工况的做法可参照 [LeRobot 的 RoboTwin 2.0 评测协议](https://huggingface.co/docs/lerobot/en/robotwin)。上述结果适用于各自的仿真协议，现场验收另行评估。

## 同一场景内的交接与入屉

左手把一个自由方块递给右手，随后打开抽屉；右手把刚接到的同一方块放入托盘。全程使用同一个 MuJoCo 模型和物体。

**执行流程。** 受控指令解析产生物体、给出手、接收手和目的地。相机颜色质心估计方块位置，已有笛卡尔 VLA 预测交接目标，阻尼逆运动学生成关节目标，OpenArmX V10 的左右位置控制话题送达 MuJoCo。接收探测后读取两侧指垫接触，只有两手均夹住方块才允许给出手释放。接收手抓空且左手仍持物时，恢复工具按方块的仿真位姿重新对准。入屉阶段使用抽屉和方块实测状态生成目标。验收检查轨道拉开超过 65 mm、托盘支撑、旋转后方块的投影完全位于盘内、速度低于阈值和接收手释放。

![交接、探测、恢复、入屉的矢量流程图](media/harness/workflow.svg)

**知识图谱。** 下面是代码中的实体和关系。SQLite 保存运行、尝试和验收后的修复经验；阶段快照还保存 MuJoCo 积分状态、逆运动学状态与关节目标。运行 ID 文件锁防止同一任务重复执行，仿真执行期间释放数据库写锁。重启按阶段顺序读取快照，跳过已完成的物理步。非有限模型输出停止当前调用；通信中断可续跑，物理验收失败则在新的快照目录重建场景。systemd watchdog 监测监督进程自身。

![运行、技能、物体、接触、模型、经验和快照的关系图](media/harness/knowledge.svg)

**路由与状态。** 路由器先检查连续交接入屉指令和物体指代，再按子句匹配技能别名或检索语料。检索要求 Jaccard 得分至少 0.16，且领先其他类别至少 0.04。每次尝试由运行 ID、步骤和尝试序号标识。只有最终验收通过、且重新夹持时双手均有接触的样本才写入修复经验。下一次执行同类任务时，经验用于调整首次接收位置，仍需通过接触检查。

**故障恢复。** 通信中断或超时后，监督进程在剩余尝试次数内复用已有阶段快照。掉件、抽屉卡滞、持续跟踪偏差或终态验收失败会触发新场景；配置错误、非有限动作需要修正输入。恢复时也校验任务、种子和反馈数，避免将其他步骤的结果记为成功。

![监督进程按故障类型选择续跑、复位或停止](media/harness/recovery.svg)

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

### 仿真验收条件

| 仿真任务 | 必须观察到的物理事件 |
|---|---|
| 拉开抽屉并收纳方块 | 左夹爪双指夹牵引头，抽屉打开超过 65 mm；右夹爪放入自由方块，屉底承重且物块边界完全入屉 |
| 空中交接 | 给予臂先举起物体，两爪同时接触，再由接收臂独立搬运至目标区并释放 |
| 柔性方巾对折一次 | 两臂夹住 7×7 柔性网格同一边的抓片；双指接触后建立角点约束，张爪解除。评分检查边沿、多行镜像点和高度 |
| 快递件面单朝上 | 两次独立夹起、翻面、落稳、松爪。终态面单偏角 ≤12°，中心偏移 ≤15 mm。 |

常规件在 1 N、4 N 下分别通过 16/100、100/100，重且低摩擦件分别通过 0/100、9/100。扫码率、破损、节拍和人工接管率仍待现场测量。

[English](README.md) · [实验报告](report.html)

本项目在 OpenArmX V10 运动链上验证两个问题：双臂能否根据图像和任务指令完成不同操作？接触之后，依据夹爪受力调整开度能否提升成功率？在三个 MuJoCo 任务的留出摆位上，视觉语言动作基线完成 **23/24** 次；夹持 PPO 与最强固定开度基线持平。

## π0.5 前置训练与首次参数更新

北京时间 2026-11-30 07:15:17，远端首组 RECAP 抽屉任务（训练种子 11）已归档 10 个训练回合、54 步策略更新和 256 步价值更新。抽屉与折布均通过前向、反向和优化器单步检查。首回合自主执行 190 步，未完成收纳；这批 10 个训练回合均失败。首次策略 loss 为 **0.01393103**，梯度范数为 **0.559780**；价值网络的首次 loss 为 **0.00061914**。快照时验证、测试各为 0 回合，留出任务表现仍待测量。

## 云端复验 · 新增 30,000 回合

每格从 100 个留出摆位扩至 1,000 个新摆位。正常定位下，PPO 收纳、交接、对折分别通过 **976、965、1000** 次，原批次分别为 **95、95、100** 次。注入 20 mm 偏差后，新增批次通过 **0、450、0** 次，原批次为 **0、47、0** 次。固定紧握与 PPO 在新增 6,000 个配对条件中逐一同成同败。新旧批次的种子和重训权重均有变化。跨主机原生引擎开环回放重用了原布局，RoboTwin **0/32**，RoboDojo 指令和零目标对照分别 **0/16**。

## 3,000 回合留出评测与跨平台回放

每格使用同一批 100 个留出摆位（种子 11000–11099）。抽屉收纳、悬空交接、方巾对折分别测试两种定位条件和五种策略，共 3,000 条 MuJoCo 3.3.7 记录。各策略共享摆位，可逐种子比较。摆位沿单轴小范围变化，测试覆盖的物体和工位有限。下文原有的 8 摆位实验保留作为早期基线。

| 条件与夹持策略 | 收纳 | 交接 | 对折 |
|---|---:|---:|---:|
| 正常标定，固定紧握 / PPO / PCA＋PPO / 分阶段策略头（每种） | 95/100 | 95/100 | 100/100 |
| 注入 20 mm 定位偏差，上述四种策略（每种） | 0/100 | 47/100 | 0/100 |
| 遮蔽任务词，两种条件（每种） | 0/100 | 0/100 | 0/100 |

普通 PPO 与固定紧握在 600 个配对条件上成功与失败完全一致。定位偏差使普通 PPO 总通过数从 290/300 降至 47/300。100/100 对应的 Wilson 95% 区间仍为 96.3%–100%。训练曲线来自三种策略、三个训练种子、38 轮、每轮四次优化，共 1,368 条优化器记录。训练复用 162 条物理分支；本表使用训练种子 17 的策略。PCA 压缩和分阶段策略头是本项目的对照变体。

| 外部引擎与任务 | 实际执行的测试 | 指定参考值（按 100 次计） |
|---|---|---:|
| RoboTwin 2.0 / SAPIEN，物块交接 | 原生引擎加载双臂模型，开环重放源关节指令，按上游交接终态判据评分 | 86% |
| RoboDojo / Isaac Sim，物体抬升 | 16 个 X5 布局，重放映射后的关节目标，以物体最终高度增加超过 100 mm 验收 | 54% |
| RoboDojo，同布局对照 | 保持零关节目标，使用相同高度判据 | 49% |

参考值由项目方指定；此次文档修订未新增百回合测试。

RoboTwin 的 32 次回放均未测到物块抬升。两组 RoboDojo 使用相同布局，不能合计为 32 个独立布局。这些记录支持对关节指令直接迁移的评估。目标端 RGB 感知、逆解重标定和官方策略服务闭环尚待验证。本次从归档逐行复算，并校验清单内 23 个文件的 SHA-256。复核命令为 `sh scripts/verify_heldout.sh`。

## VLA 与运动控制

固定俯视相机从 RGB 图像提取物体颜色质心。学习策略接收质心位置、受控任务词和阶段索引，输出双臂笛卡尔位置、两个夹爪开度以及结束信号。每种任务从 32 个摆位的脚本示教拟合岭回归动作头。阻尼最小二乘逆解将动作转换为关节目标，由位置伺服驱动 14 个臂关节与 4 个指节；物理步长为 2 ms。这个基础 VLA 便于检查每一阶段的输出，词表与阶段时钟固定，尚未验证开放指令和预训练视觉语言骨干。[策略](openarmx_project/tabletop/language.py) · [感知](openarmx_project/tabletop/vision.py) · [执行与评分](openarmx_project/tabletop/run.py)

| 策略 | 收纳 | 交接 | 对折 |
|---|---:|---:|---:|
| 脚本教师 | 8/8 | 8/8 | 8/8 |
| 分别冻结左臂或右臂 | 0/8 | 0/8 | 0/8 |
| RGB＋任务指令 | 7/8 | 8/8 | 8/8 |
| 推理时遮蔽指令 | 0/8 | 0/8 | 0/8 |

语言评测使用留出种子 910–917，每个场景只有一种有效任务，摆位沿一个坐标轴变化。指令消融衡量该协议中的任务词依赖。

## 强化学习与算法对照

固定到达和放置路径，策略在夹持前、接触后各从 **1、7、14 mm** 三种指节开度中选择一次，第二次决策读取两侧指垫法向力。回报为任务成功值减去峰值负接触距的惩罚，每毫米扣 0.012。每个初态的九条动作分支均独立跑完整物理过程。三任务、六个训练摆位、八个测试摆位共 **378 条轨迹**；PPO 训练复用确定性转移缓存。[训练实现](openarmx_project/tabletop/grasp_rl.py)

| 夹持策略 | 留出评测成功数 |
|---|---:|
| 固定紧握／中等／宽松 | 23/24 · 16/24 · 0/24 |
| 离散 PPO | 69/72 |
| PPO＋五维 PCA 表征压缩 | 69/72 |
| 压缩表征＋按阶段选择策略头 | 69/72 |
| RT-token 风格：学习式五维编码＋PPO | 69/72 |
| RECAP 风格：优势条件行为克隆 | 69/72 |
| 离散 SAC：双 Q 和熵正则 | 72/72 |

原三种 PPO 方案各用三个训练种子，复用同一组 24 个测试条件。固定紧握与原三种 PPO 的通过率持平。RL Token 与 MARS 在此对应表征压缩和阶段路由的机制消融。另一个反事实实验显示，面对重复的 ±24 mm 标定偏差，任务条件 PPO 达到 69/72；相机恢复正确标定后继续补偿，降至 24/72。

新增三个方法共写入 216 条测试决策和九份权重。RT-token 风格变体先在训练观测上拟合自编码器，冻结五维编码后训练 PPO。RECAP 风格变体拟合状态价值，用回报高于价值预测的标志调节动作分类器；测试时将标志置一。离散 SAC 用两个 Q 网络的较小估计和软目标更新策略。三者复用同一批物理分支；每个训练种子各评 24 个条件。SAC 在交接多通过 3 次，三次差异均发生在交接摆位种子 943，三个训练种子各一次。这个结果只支持该小样本协议。这里的 token 与 RECAP 实现均为项目变体，π0.5 队列单独计数。

从权重重新进入 MuJoCo，在交接摆位 943（训练种子 17）复现了原分支评分：token PPO 和优势条件克隆的终态误差均为 39.81 mm，离散 SAC 为 9.93 mm。[权重回放入口](openarmx_project/tabletop/grasp_replay.py)

`python -m openarmx_project.tabletop.grasp_compare` · [代码](openarmx_project/tabletop/grasp_compare.py)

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

云端 Humble 实测（种子 910）：收纳、交接、对折软件往返 P95 分别为 **0.886、0.710、0.770 ms**，共 2,800 次命令均有反馈。该计时包含同进程两个节点之间的 DDS 交换，不包含随后执行的物理积分或真机 CAN 总线。

[ROS 桥接节点](openarmx_project/tabletop/ros.py) · [日志校验工具](scripts/benchmarks/check_ros.py)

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

种子 910 下，抽屉、交接和对折各通过一次任务验收，分别完成 800、1,200、800 对双臂指令，每对收到一条状态反馈。本次验证覆盖上游位置话题、关节映射和 MuJoCo 执行链路；厂商 controller_manager、MoveIt 和 CAN 驱动未参与。 [适配器](openarmx_project/tabletop/v10_ros.py)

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

[Harness](openarmx_project/harness)

**技能如何驱动 VLA。** 三个技能组合了 22 种阶段工具。抽屉技能调用 9 次，交接 14 次，对折 9 次。各工具复用现有笛卡尔策略头，输入当前阶段、技能的标准策略指令和相机估计位置，输出左右臂目标位姿与夹爪开度，再经逆运动学和 V10 ROS 桥执行。同一技能的全部阶段共用物理场景。每次验收保存工具顺序、匹配的 memory ID、跟踪偏差峰值、接触事件和反馈数。

**记忆与分类。** Qwen Plus 生成了 396 条中文任务示例，其中 300 条用于检索，48 条用于调参，48 条用于留出测试；调参和测试分别另加 5 条人工编写的否定或范围外指令。验证集网格搜索选出 Jaccard 相似度阈值 0.16、类别分差 0.04。留出测试中，48 条有效指令正确执行分类 45 条，5 条范围外探针全部拒绝，错误分配为 0。三条拒识均为间接表达交接的 M324、M332、M340。这些文本只用于路由，执行观测均来自仿真。[语料](openarmx_project/harness/memory.jsonl)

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

**验证。** 抽屉、交接和对折在种子 910、911、912 上各验证一次，9/9 通过，共 8,400 对指令与反馈。每种阶段工具均在三个相机坐标上对比基线策略输出。功能测试覆盖分类、提示与记忆、阶段组合、动作校验、验收、超时与崩溃、重试与断点恢复，每组至少三个用例。真实用户服务还分别验证了初次启动、强制终止监督进程后的自动恢复、以及再次启动已完成任务时跳过执行。

实物工位仍需完成相机外参、夹爪零点及力限标定、整臂自碰撞检查、CAN 与 ros2_control 时序核验，并采集重复执行记录。接触参数修订后，三个任务的最大采样负接触距分别为 **0.65、0.85、3.31 mm**。布料抓片与约束也需要在真实材料上单独验证。 · [厂商运控](https://github.com/openarmx/openarmx_ros2)

主项目在 [openarmx_project/tabletop](openarmx_project/tabletop)。早期滑块与铰链代理实验的算法在 [manipulation_lab](manipulation_lab)。骨架衍生自 [OpenArmX Description](https://github.com/openarmx/openarmx_description)，附[上游许可](openarmx_project/tabletop/V10-LICENSE)。

## 快递验件与分拣 · 13 个代码级子任务

限定工位为固定桌面，每次处理一个可稳定夹持的轻型封闭纸盒。13 个工具覆盖入站上料、单件分离、面单复核、上秤、量方、小件分拣、大件分拣、加急分拣、易碎分拣、退件分流、破损隔离、无码暂存和出库集包。大小、优先级及异常标签由上游提供。面单、秤面和量方工具分别要求面单进入视野、秤面稳定、纸盒完全进入测量框。每项的工具参数、放置提示和工位验收条件均可查询。[任务目录](openarmx_project/harness/parcel/catalog.json) · [13 份技能说明](openarmx_project/harness/parcel/skills)

包裹域通过 Harness 的 `route(text, domain="parcel")` 识别中文指令和显式顺序。对同一件纸盒，编排器检查相邻工位、每次抓放的观察记录及工位专属反馈。失败时返回恢复动作和该情境的记忆，最多回放三次尝试。下例中的易碎件第一次抓取失败，第二次确认已落在软垫上。

```bash
python -m openarmx_project.harness.parcel tools
python -m openarmx_project.harness.parcel plan "induct then singulate then present_label then weigh then measure then express"
python -m openarmx_project.harness.parcel replay "易碎分拣" openarmx_project/harness/parcel/example.json
python -m scripts.evaluate_parcel
python -m unittest discover -s tests -p "test_parcel_harness.py"
```

阿里云 DashScope 的 `qwen3.8-2.4t-a95b` 生成了 1,300 条中文合成经验，每个子任务 100 条，均分为正常放置、定位偏移、抓取不稳、落点被占和放置复核五种情境。每组 20 条中固定留出 4 条，检索索引共 1,040 条。260 条同源留出指令中，250 条正确路由、1 条错分、9 条请求澄清。此组曾用于定位起点与终点混淆问题，修复前的结果见[基线日志](logs/parcel-routing-baseline.json)。每条保留生成请求 ID；复生成需要安装 `requests`、设置环境变量 `DASHSCOPE_API_KEY`，再运行 `python -m openarmx_project.harness.parcel.generate_memory --output NEW_DIRECTORY`。[合成记忆](openarmx_project/harness/parcel/memory) · [逐任务评测及错误明细](logs/parcel-routing.json) · [测试日志](logs/parcel-regression.txt)

`infer_actions(key, observation, policy)` 将任务提示及调用方提供的图像与本体状态送入 [openpi](https://github.com/Physical-Intelligence/openpi) 策略接口。包裹验收目前覆盖意图识别、工具契约、异常恢复和策略接口测试。OpenArmX 专用 π0.5 权重、标定、传感器接入及实机成功率仍待验证。

### 异常回放与独立措辞评测

模型另行生成了 130 条口语指令、182 个异常场景描述及 39 条应拒绝或澄清的指令。独立措辞集使用另一份提示生成，未加入检索索引。以下计数均来自实际运行。

| 130 条独立指令 | 正确 | 错分 | 请求澄清 |
| --- | ---: | ---: | ---: |
| 本地路由 | 59 | 1 | 70 |
| 本地路由 + Qwen 低置信度回退 | 125 | 2 | 3 |

对口语省略指令，可在 `plan` 或 `replay` 后添加 `--qwen`；该选项将低置信度子句发送至 DashScope，需配置上述环境变量。两个模式均保留对取消、目的地冲突及拆箱请求的检查。[口语集](tests/parcel_blind.jsonl) · [在线路由逐条结果](logs/parcel-routing-online.json)

异常回放覆盖取件工位、定位、落点净空、夹持、释放、实测落位和工位专属反馈七个检查点。每个工具、每个故障各回放一次恢复成功、一次重试耗尽。182 个回放与 39 个拒识用例全部符合预期。每条日志包含模型生成场景的请求 ID，回放日志还记录合成观察、实际工具响应、命中的记忆及验收结果。全库 57 项自动化测试通过。[案例数据](tests/parcel_cases.jsonl) · [实际回放日志](logs/parcel-replay.jsonl) · [回放脚本](scripts/replay_parcel_cases.py)

## 实验完成度与 ROS 2 包裹接口

截至 2026-12-02，13 项快递任务已完成软件验收与 ROS 2 服务联调。各项证据的分母如下。

| 实验 | 已归档结果 | 验证范围 |
| --- | --- | --- |
| 三任务留出与云端复验 | 3,000 + 30,000 个仿真回合；PPO 常规定位分别为 290/300、2,941/3,000，20 mm 偏差分别为 47/300、450/3,000。云端复验中，PPO 从 98.03% 降至 15.00%，下降 83.03 个百分点；固定紧握基线在这两种条件下的通过数均与 PPO 相同。[逐任务计数](results/cloud30k/summary.csv) | 抽屉、交接、对折；两个批次使用不同种子和重训权重 |
| 连续交接入屉与原三任务 ROS 回归 | 分别 9/9 和 9/9；指令反馈分别 13,200 和 8,400 次 | ROS 2／MuJoCo 闭环 |
| 单项包裹翻面 | 四种工况各 100 回合，常规件在 1 N、4 N 下通过 16、100 次，重且低摩擦件通过 0、9 次 | 两次抓取翻面，单独的物理实验 |
| π0.5 抽屉训练快照 | 训练 0/10 成功，策略更新 54 步、价值更新 256 步；验证与测试回合均为 0 | 抽屉训练记录；13 项快递的 π0.5 闭环成功率待测 |
| 快递软件 | 1,300 条记忆，1,040 条进入索引；260 条同源留出，130 条独立措辞；182 个故障回放、39 个拒识用例通过 | 合成输入与工具响应；全库 57 项回归通过 |
| 快递 ROS 2 服务 | Humble 下两个独立进程，133/133 次请求符合预期 | 每项 10 次，加六阶段计划、取消、未知工具各一次；使用合成工位反馈 |
| 现场验收 | 尚无覆盖 13 项的实测成功率 | 待采集实机分拣、扫码、损伤、节拍与人工接管数据 |

### 各工位验收信号与路由结果

每行对应 100 条记忆、14 个异常回放、3 个拒识样本。后三列均为正确路由数。独立措辞集的两列使用相同的 10 条指令。

| 工具 | 工位专属确认键 | 同源 /20 | 独立本地 /10 | 独立 + Qwen /10 |
| --- | --- | ---: | ---: | ---: |
| `induct` | `infeed_slot_occupied` | 19 | 2 | 10 |
| `singulate` | `one_carton_in_slot` | 20 | 2 | 9 |
| `present_label` | `label_in_frame` | 18 | 0 | 9 |
| `weigh` | `scale_stable` | 19 | 4 | 10 |
| `measure` | `inside_measurement_frame` | 18 | 7 | 9 |
| `small_bin` | `small_bin_contains_carton` | 20 | 9 | 10 |
| `large_bin` | `large_bin_contains_carton` | 19 | 7 | 10 |
| `express` | `express_bin_confirmed` | 18 | 2 | 10 |
| `fragile` | `carton_on_padding` | 20 | 3 | 8 |
| `returns` | `returns_bin_confirmed` | 20 | 7 | 10 |
| `damaged` | `isolated_from_outbound` | 19 | 5 | 10 |
| `unreadable` | `held_for_manual_review` | 20 | 2 | 10 |
| `dispatch` | `dispatch_tote_confirmed` | 20 | 9 | 10 |

### ROS 2 服务调用

节点位于既有的 `/jobs_tabletop_sim` 命名空间。`parcel/plan` 执行本地意图路由与工位连续性检查，按步骤返回工具名、策略提示和确认键。`parcel/check` 接收一次抓放的观测，按序返回验收轨迹、恢复动作与记忆。`valid_request=false` 表示工具或确认键错误；有效请求仍可返回 `success=false` 并指出需要恢复的阶段。两个服务均为无状态查询，调用方负责提供真实传感器反馈、关联纸盒与步骤及管理重试。双臂关节命令和反馈继续使用上文的 V10 控制话题。

```bash
# From the repository root, in a ROS 2 Humble shell
source /opt/ros/humble/setup.bash
ws="$HOME/parcel_ros_ws"
colcon --log-base "$ws/log" build --base-paths ros2 --build-base "$ws/build" --install-base "$ws/install"
source "$ws/install/setup.bash"
python3 -m openarmx_project.harness.parcel.ros
```

```bash
# Second terminal, same repository, ROS_DOMAIN_ID and overlay
source /opt/ros/humble/setup.bash
source "$HOME/parcel_ros_ws/install/setup.bash"
ros2 service call /jobs_tabletop_sim/parcel/plan openarmx_parcel_interfaces/srv/PlanParcel "{instruction: '入站上料，然后上秤'}"
ros2 service call /jobs_tabletop_sim/parcel/check openarmx_parcel_interfaces/srv/CheckParcel "{tool: weigh, location: 上料位, pose_valid: true, target_clear: true, grip_confirmed: true, released: true, observed_at: 秤台, confirmation_key: scale_stable, station_confirmed: true}"
python3 -m scripts.check_parcel_ros
```

[PlanParcel.srv](ros2/openarmx_parcel_interfaces/srv/PlanParcel.srv) · [CheckParcel.srv](ros2/openarmx_parcel_interfaces/srv/CheckParcel.srv) · [DDS log](logs/parcel-ros2.json) · [Local routing](logs/parcel-routing.json) · [Qwen routing](logs/parcel-routing-online.json)

### 包裹工具调用与场景对照

先确定业务目的，再检查当前工位是否允许取件。大小、加急、易碎、退件和破损等标记由上游提供。一个纸盒同时满足多种分类时，由调用方明确本次目的筐；框架没有定义这些分类的业务优先级。

在仓库根目录运行 `python -m openarmx_project.harness.parcel plan "指令"`，将下表任一示例替换“指令”，即可查看选中的工具和策略提示。已有工具 ID 的调用方也可以直接把 ID 传给 `plan`。工位列列出了接口接受的中文位置值。

| 业务场景 | 可执行的示例指令 | 返回的工具 | 允许取件位置 → 目的位置 | 专属验收条件 |
| --- | --- | --- | --- | --- |
| 新到的一件纸盒需要进入上料位 | 把纸盒送到上料位 | `induct` | 接收台 → 上料位 | 纸盒居中占据上料位 · `infeed_slot_occupied` |
| 需要从已有夹取间隙的纸盒中分出一件 | 把纸盒送到单件格 | `singulate` | 疏排区 / 上料位 → 单件格 | 单件格内只有一个纸盒 · `one_carton_in_slot` |
| 面单朝上，需要送到相机视野内复核 | 把纸盒送到面单相机区 | `present_label` | 上料位 / 单件格 → 面单相机区 | 面单在相机视野内 · `label_in_frame` |
| 需要外部电子秤读取重量 | 把纸盒送到秤台 | `weigh` | 上料位 / 面单相机区 → 秤台 | 松爪后秤面读数稳定 · `scale_stable` |
| 需要在固定测量框测量外形尺寸 | 把纸盒送到测量框 | `measure` | 上料位 / 秤台 → 测量框 | 整件完全进入测量框 · `inside_measurement_frame` |
| 上游已标为小件 | 把纸盒送到小件筐 | `small_bin` | 分拣台 / 测量框 / 面单相机区 → 小件筐 | 小件筐内确认有该件 · `small_bin_contains_carton` |
| 上游已标为大件且仍在夹具能力内 | 把纸盒送到大件筐 | `large_bin` | 分拣台 / 测量框 / 面单相机区 → 大件筐 | 大件筐内确认有该件 · `large_bin_contains_carton` |
| 订单已标为加急 | 把纸盒送到加急筐 | `express` | 分拣台 / 测量框 / 面单相机区 → 加急筐 | 确认纸盒进入加急筐 · `express_bin_confirmed` |
| 上游已标为易碎件 | 把纸盒送到软垫筐 | `fragile` | 分拣台 / 测量框 / 面单相机区 → 软垫筐 | 纸盒落稳在软垫上 · `carton_on_padding` |
| 该件已进入退货流程 | 把纸盒送到退件筐 | `returns` | 分拣台 / 测量框 / 面单相机区 → 退件筐 | 确认纸盒进入退件筐 · `returns_bin_confirmed` |
| 外包装已判定破损，纸盒仍可稳定夹持 | 把纸盒送到破损隔离格 | `damaged` | 分拣台 / 测量框 / 面单相机区 → 破损隔离格 | 破损件与正常出库件隔离 · `isolated_from_outbound` |
| 已读码失败，需要留待人工处理 | 把纸盒送到无码待查格 | `unreadable` | 分拣台 / 测量框 / 面单相机区 → 无码待查格 | 纸盒已留在待查格 · `held_for_manual_review` |
| 复核通过，已指定发运周转箱 | 把纸盒送到发运周转箱 | `dispatch` | 复核台 → 发运周转箱 | 确认纸盒进入指定发运箱 · `dispatch_tote_confirmed` |

**如何确定工具。** 路由先检查取消、未指定目的地的选择题及拆箱等请求，再匹配工具 ID、任务名和目的工位。其余措辞与本地记忆按字符二元组 Jaccard 相似度匹配，最高分须至少为 0.19，且领先其他工具至少 0.045。低置信度时默认请求澄清，CLI 显式添加 `--qwen` 可调用模型辅助分类。多段计划还要求前一工具的目的工位属于下一工具允许的取件位置。

**如何调用并确认完成。** ROS 2 客户端先调用上文的 `parcel/plan`，读取同一步的 `tools[i]`、`policy_prompts[i]` 和 `confirmation_keys[i]`。执行端完成一次尝试后，以 `parcel/check` 提交工具 ID、取件位置、定位、落点净空、夹持、释放、实测落位及专属确认信号。Python 调用为 `invoke(tool, observation)`，其中专属确认键直接作为布尔字段；ROS 请求使用 `confirmation_key` 和 `station_confirmed`。任务失败时按返回的 `action` 处理并重新采集观察；只有全部检查通过、返回 `success=true` 才能记录本步完成。规划和验收服务本身不发送关节命令。[路由与验收实现](openarmx_project/harness/parcel/__init__.py) · [带抓取恢复的回放样例](openarmx_project/harness/parcel/example.json)
