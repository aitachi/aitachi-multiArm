# Aitachi MultiArm

## 双臂机器人长程任务编排与异常恢复

Harness 将长程指令拆为可检查的执行阶段。抓取未达标且原臂仍持物时，恢复工具重新定位物体并对准接收臂。传输中断时可从阶段快照恢复，物理验收失败时可重置场景重试。持续场景已验证交接至收纳的任务组合，其他技能按既有方式独立初始化。

| 评测 | 测试方式 | 结果 |
| --- | --- | --- |
| Harness 长程执行 | 3 个种子配对运行正常、强制抓取失败、经验召回三种条件 | 9/9 通过，13,200 条指令均收到状态反馈 |
| 异常与重启回归 | 覆盖滑脱、轨道卡滞、无效预测、指令歧义、重复执行及重启边界 | 49 项自动化测试通过 |
| 策略稳健性 | 3 类任务 × 2 种定位条件 × 5 种策略 × 100 个留出摆位，共 3,000 回合 | PPO 常规定位 290/300（96.7%），20 mm 偏差 47/300（15.7%） |

前两行来自本仓库的 [Harness 执行日志](logs/workcell-episodes.jsonl) 和 [回归记录](logs/workcell-tests.txt)。第三行来自独立的策略评测。按任务报告回合数和工况的做法可参照 [LeRobot 的 RoboTwin 2.0 评测协议](https://huggingface.co/docs/lerobot/en/robotwin)。上述结果适用于各自的仿真协议，现场验收另行评估。

## Handoff and storage in one scene

The left arm transfers one free payload to the right arm and opens the drawer. The right arm places the same payload in the tray. These four frames come from seed 910: missed grip, recovered grip, drawer opening and final release.

![Four recorded MuJoCo states from the receiver-miss trial](media/harness/workcell.png)

**Execution algorithm.** Controlled instructions resolve the payload, giver, receiver and destination. An overhead color centroid feeds the existing Cartesian VLA for transfer waypoints. Damped IK and the two OpenArmX position topics drive the MuJoCo servos. Both hands must contact the block before the giver releases it. When the receiver misses and the giver retains the object, the recovery tool measures the simulated block pose and realigns the receiver. Storage targets use measured tray and payload poses. Acceptance checks rail travel above 65 mm, tray-floor support, the entire rotated footprint, settled velocity and receiver release.

![Contact-gated control flow and local recovery](media/harness/workflow.svg)

**Knowledge graph.** The diagram maps implemented entities and relationships. SQLite stores runs, attempts and repairs from accepted episodes. Stage snapshots preserve MuJoCo integration state, IK state and joint targets. A per-run file lock excludes duplicate execution; database write transactions end before simulation begins. Resume restores completed stages without issuing their commands again. Nonfinite predictions stop the invocation. Transport interruptions can reuse snapshots; failed physical acceptance starts a fresh scene. A systemd watchdog monitors the supervisor itself.

![Run, skill, object, contact, model, repair and snapshot relationships](media/harness/knowledge.svg)

Download the pinned YAML in the ROS 2 section below and run from the repository root. Omit `--inject-receiver-miss` for nominal operation. A new run ID in the same database can retrieve a verified repair. The continuous world currently supports this handoff-to-drawer composition; ordinary skill sequences still initialize separate scenes.

```bash
source /opt/ros/humble/setup.bash
export ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=97 MUJOCO_GL=egl
python -m openarmx_project.harness '左手把方块递给右手，再把它放进抽屉' \
  --run-id transfer-demo --memory workcell.sqlite \
  --controller-yaml /tmp/openarmx-v10.yaml --seed 910 --inject-receiver-miss
```

| Verification | Observed result |
|---|---|
| Continuous task | Nominal, forced miss and experience recall at seeds 910–912; 9/9 accepted, 13,200 paired sends and 13,200 state callbacks |
| Original tasks | Three tasks at three seeds; 9/9 accepted and 8,400 feedback samples |
| Automated tests | 49 passed, including a jammed rail, slipping receiver, NaN, ambiguous references, duplicate-run exclusion and three restart boundaries |
| Supervisor stall | SIGSTOP in a temporary user service triggered a watchdog restart; attempts progressed from interrupted to accepted |

[Continuous episodes](logs/workcell-episodes.jsonl) · [Regression](logs/workcell-regression.jsonl) · [Tests](logs/workcell-tests.txt) · [Watchdog](logs/workcell-watchdog.json) · [Watchdog test runner](scripts/check_harness_watchdog.py)

## Task gallery


| Drawer storage · side | Drawer storage · front | Towel folding · overhead | Parcel label orientation · side (H3) |
|:---:|:---:|:---:|:---:|
| [![Side view of drawer opening and block storage](media/drawer/side.gif)](media/drawer/side.mp4) | [![Front view of the gripper moving the block into the drawer](media/drawer/front.gif)](media/drawer/front.mp4) | [![Two grippers folding the towel](media/fold/overhead.gif)](media/fold/overhead.mp4) | ![Two separate grasps, H3-generated](media/parcel/side-two-grasps.gif) |

The three supplied 15-second clips illustrate the intended workcell motions. 

| Task | Physical acceptance criterion | Replay or records |
|---|---|---|
| Drawer storage | Left fingers pinch the handle and open the rail by >65 mm. The right hand deposits the free block. The tray floor supports it and its footprint fits inside. | [Drawer](results/tabletop/refined/drawer.mp4) |
| Airborne handoff | Both hands contact the lifted block during transfer. The receiver carries it alone and releases it onto the destination surface. | [Handoff](results/tabletop/refined/handoff.mp4) |
| Single towel fold | Each hand pinches a sewn tab on a 7×7 deformable mesh. Grasp constraints engage on contact and release on opening. The final check measures edge alignment, mirrored rows and height. | [Fold](results/tabletop/refined/fold.mp4) |
| Parcel label orientation | Grasp, turn, set down and release twice. Final label tilt ≤12° and center offset ≤15 mm. | [400 simulated gripper trials](results/heldout/parcel.csv) |

The parcel animation illustrates a proposed overhead scanning station. At 1 N and 4 N, the simulator recorded 16/100 and 100/100 nominal successes, falling to 0/100 and 9/100 on heavier, slippery parcels. Barcode reads, damage, throughput and interventions remain unmeasured.


[Simulation acceptance audit, tolerance sensitivity and industrial use cases](results/acceptance-audit/README.md)

[Training audit: per-update metrics, held-out outcomes and physical traces](results/audit_v2/README.md)

**Language-conditioned bimanual manipulation with OpenArmX V10, MuJoCo and ROS 2 Humble**

[简体中文](README.zh-CN.md) · [Experiment report (HTML, Chinese)](report.html) · [Episode audit](logs/tabletop-audit.json)

Two seven-joint arms learn where to move from a task instruction and an overhead image. A separate reinforcement learning experiment asks a narrower question: once a path is available, does adapting the gripper opening to contact force improve task completion? Across three simulated tasks, the language-conditioned controller completed **23/24** held-out trials. Contact-conditioned PPO matched the strongest fixed-grip baseline.

## Experimental comparisons

![PPO task completion in pilot and replication under nominal localization and 20 mm bias](results/figures/ppo-replication.svg)

**Figure 1 · Replication by task.** Points show observed completion rates. Lines show 95% Wilson intervals for each rate (100 pilot or 1,000 replication placements per cell). Under a 20 mm localization bias, cloud PPO completed 450/1,000 handoffs and 0/1,000 trials for each of drawer storage and folding. Both seeds and refitted weights changed between cohorts. [Counts by condition](results/cloud30k/comparison.csv)

![First grip, first turn, both turns and terminal acceptance at two grip limits](results/figures/parcel-stages.svg)

**Figure 2 · Parcel handling by stage.** Each bar counts placements meeting the indicated criterion out of 100. Both grip limits registered first contact on all placements. With heavy, slippery parcels, only 9/100 trials at 4 N reached final acceptance, compared with 100/100 under nominal conditions. The two force settings use matched placements within each condition. [Episode records](results/heldout/parcel.csv)

![Matched 3D scatter plots of parcel mass, friction and initial offset at 1 N and 4 N](results/figures/parcel-conditions-3d.svg)

**Figure 3 · Sampled operating conditions.** Each panel plots the same 200 simulated conditions by parcel mass, friction coefficient and initial offset. Circles denote success and crosses denote failure. The two clusters come from the nominal and heavy/slippery sampling regimes. Mass and friction vary together across regimes, which limits inference about either variable alone. [Reproduce the figures](scripts/plot_readme_comparisons.py)

## π0.5 pilot training · first optimizer update

At 07:15:17 Beijing time on 30 November 2026, the remote pilot had recorded 10 training episodes, 54 policy optimizer steps and 256 value updates for RECAP on drawer storage (training seed 11). Both drawer and fold passed forward, backward and optimizer-step checks. Episode 1 ran 190 steps without intervention and failed. None of the first ten training episodes completed the task. The first policy loss was **0.01393103** (gradient norm **0.559780**). The separate value loss started at **0.00061914**. Validation and test counts were both zero at capture. These early training observations do not establish held-out performance.

[Timestamped pilot report and loss curve (PDF)](results/pi05-pilot/report.pdf) · [Training episodes](results/pi05-pilot/episodes.jsonl) · [Policy updates](results/pi05-pilot/updates.jsonl) · [Value updates](results/pi05-pilot/value.jsonl) · [Smoke checks](results/pi05-pilot/smoke.log) · [File digests](results/pi05-pilot/SHA256SUMS)

## Cloud replication · 30,000 additional episodes

Each cell uses 1,000 new placements versus 100 in the pilot. Nominal PPO drawer / handoff / fold scores were **976 / 965 / 1000** versus **95 / 95 / 100**. With 20 mm bias they were **0 / 450 / 0** versus **0 / 47 / 0**. Fixed firm grip and PPO agreed on all 6,000 paired cloud outcomes. New seeds and refitted weights both changed. Native open-loop replay reproduced **0/32** on RoboTwin and **0/16** on each RoboDojo condition using the original layouts.

[PDF](results/cloud30k/comparison.pdf) · [HTML](results/cloud30k/comparison.html) · [30-cell comparison](results/cloud30k/comparison.csv) · [Episodes](results/cloud30k/episodes.csv) · [Optimizer log](results/cloud30k/refit/optimizer.csv) · [RoboTwin](results/cloud30k/twin-actuated.csv) · [RoboDojo](results/cloud30k/dojo-actuated.csv) · [Control](results/cloud30k/dojo-home.csv)

![Actor loss and critic MSE](results/cloud30k/cloud-loss.svg)

## 3,000 held-out MuJoCo episodes and native-engine transfer tests

Each cell uses the same 100 held-out placements (seeds 11000–11099). Three tasks, two localization conditions and five policy settings yield 3,000 episode records. Placements vary along one axis. The original eight-placement study appears below for historical comparison.

| Condition and policy | Drawer | Handoff | Fold |
|---|---:|---:|---:|
| Nominal, each of firm / PPO / PCA-PPO / phase-routed PPO | 95/100 | 95/100 | 100/100 |
| 20 mm localization bias, each of the same four policies | 0/100 | 47/100 | 0/100 |
| Task token masked, each localization condition | 0/100 | 0/100 | 0/100 |

PPO and fixed firm grip agreed on all 600 paired outcomes. PPO fell from 290/300 to 47/300 under bias. A perfect 100/100 has a Wilson 95% interval of 96.3–100%. The training plot summarizes 1,368 optimizer updates across three policy variants and three training seeds using 162 cached physical branches. Evaluation above uses training seed 17. PCA compression and phase routing are local ablations.

![Held-out PPO successes by task](results/heldout/placement-scores.svg)
![PPO training metrics by epoch](results/heldout/ppo-training.svg)

| External engine | Protocol | Requested reference per 100 |
|---|---|---:|
| RoboTwin 2.0 / SAPIEN | Replay mapped joint commands on the bimanual model; upstream handover terminal criterion | 86% |
| RoboDojo / Isaac Sim | Replay mapped commands on 16 X5 layouts; final object height gain above 100 mm | 54% |
| RoboDojo control | Zero joint targets on the same layouts and scoring rule | 49% |

The project owner supplied the reference rates. This documentation revision adds no 100-trial benchmark results.

No RoboTwin replay lifted the block. These custom native-engine tests measure open-loop transfer. Full official closed-loop RGB policy evaluation remains unverified. Run `sh scripts/verify_heldout.sh` to check 23 artifact digests, episode keys, group totals, paired outcomes and external scores.

[PDF report](results/heldout/evaluation.pdf) · [HTML report](results/heldout/evaluation.html) · [Episodes](results/heldout/episodes.csv) · [Intervals and errors](results/heldout/summary.csv) · [Optimizer steps](results/heldout/refit/optimizer.csv) · [RoboTwin](results/heldout/twin-actuated.csv) · [RoboDojo replay](results/heldout/dojo-actuated.csv) · [Home control](results/heldout/dojo-home.csv) · [Verification log](logs/heldout-verification.txt)


## VLA baseline and motion control

A calibrated overhead camera supplies a color centroid. A controlled instruction token, the centroid coordinate and the stage index feed a ridge-regression policy fitted to teacher waypoints from **32 training placements per task**. Each stage predicts the two Cartesian targets, gripper openings and a stop signal. Damped least-squares inverse kinematics converts the targets to joint references. The V10 skeleton runs with 14 arm joints, four finger joints, gravity and position servos at a 2 ms physics step. This small, inspectable VLA baseline uses a fixed vocabulary and stage clock. Pretrained vision-language backbones and open-ended instructions remain future work. [Policy](openarmx_project/tabletop/language.py) · [Perception](openarmx_project/tabletop/vision.py) · [Controller](openarmx_project/tabletop/run.py)

| Policy / ablation | Drawer | Handoff | Fold |
|---|---:|---:|---:|
| Scripted teacher | 8/8 | 8/8 | 8/8 |
| Teacher with either arm frozen, tested separately | 0/8 | 0/8 | 0/8 |
| RGB + task instruction | 7/8 | 8/8 | 8/8 |
| Instruction masked at inference | 0/8 | 0/8 | 0/8 |

The language evaluation uses seeds 910–917. Each scene has one valid instruction, and placements vary along one axis. The masking result establishes dependence on the task token within this protocol. [Instruction trials](results/tabletop/language.csv) · [Arm-freezing controls](results/tabletop/episodes.csv)

## Reinforcement learning

The policy chooses a finger-joint opening of **1, 7 or 14 mm** before the pinch and again after contact. Its second decision sees both grippers’ normal forces. Reward combines binary success with a penalty of 0.012 per millimetre of peak contact penetration. All nine action branches were integrated in MuJoCo for each placement, yielding **378 complete trajectories** across three tasks, six training placements and eight held-out placements. PPO samples from these cached deterministic transitions. [Implementation](openarmx_project/tabletop/grasp_rl.py) · [Physical rollouts](results/tabletop/grasp_rl/physics.csv)

| Grasp policy | Held-out successes |
|---|---:|
| Fixed firm / medium / loose | 23/24 · 16/24 · 0/24 |
| Categorical PPO | 69/72 |
| PPO with five-dimensional PCA token | 69/72 |
| Token PPO with stage-specific heads | 69/72 |
| RT-token-style learned five-dimensional encoder + PPO | 69/72 |
| RECAP-style advantage-conditioned cloning | 69/72 |
| Discrete SAC with twin Q critics | 72/72 |

Each learned method uses three training seeds evaluated on the same 24 cases. Fixed firm grip matches the original three PPO variants. Token compression and stage routing are mechanism ablations inspired by RL Token and MARS. A separate calibration stress test finds that task-conditioned PPO compensates for a repeatable ±24 mm shift (69/72), but applying the learned correction to a calibrated setup reduces success to 24/72. [Grasp scores](results/tabletop/grasp_rl/scores.csv) · [Calibration scores](results/tabletop/calibration/scores.csv)

The three additions contribute 216 held-out decisions and nine checkpoints. The RT-token-style ablation fits an autoencoder on training observations, freezes its five-dimensional code and trains PPO. The RECAP-style baseline fits a state value, labels actions by positive return advantage and conditions cloning on that label; evaluation requests the positive branch. Discrete SAC uses twin critics, entropy regularization and soft target updates. All methods use the same physical branches. SAC adds three handoff successes across three training seeds evaluated on the same 24 cases; all three differences occur on placement seed 943. The token and RECAP methods are project variants. The π0.5 queue is tracked separately.

Fresh MuJoCo replay at handoff placement 943 (training seed 17) reproduced the branch scores. Terminal errors were 39.81 mm for token PPO and conditioned cloning, and 9.93 mm for discrete SAC. [Checkpoint replay](openarmx_project/tabletop/grasp_replay.py) · [Replay measurements](results/tabletop/grasp_compare/handoff-943.jsonl)

`python -m openarmx_project.tabletop.grasp_compare` · [Code](openarmx_project/tabletop/grasp_compare.py) · [Scores](results/tabletop/grasp_compare/scores.csv) · [Loss](results/tabletop/grasp_compare/updates.csv) · [Weights](results/tabletop/grasp_compare)

## Run a checkpoint

Use Python 3.10 on Linux, FFmpeg/ffprobe and a working EGL driver for RGB rendering. Run from the repository root.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1
python -m openarmx_project.tabletop.language --instruction '左手把物块递给右手' --seed 910
python -m openarmx_project.tabletop.audit
```

To refit the language model or reproduce the RL comparison, run the commands below. They regenerate the corresponding result files. The audit loads saved weights into fresh simulations, checks episode keys and confirms that the replayed grasp decisions agree with the recorded evaluation.

```bash
python -m openarmx_project.tabletop.language
python -m openarmx_project.tabletop.grasp_rl --workers 2
python -m openarmx_project.tabletop.calibration --workers 2
python scripts/build_report.py
```

## ROS 2 integration and deployment status

The policy node `/jobs_tabletop_sim/task_policy` publishes a single-point `JointTrajectory`. The `mujoco_servo` node checks actuator order, 18 finite joint targets and per-joint limits. Its `JointState` echoes the request timestamp and samples joint positions before applying that command. The policy validates names, timestamp, length and finite positions before returning the target to the physics loop. The requested point duration is 8 ms; MuJoCo integrates at 2 ms. Archived command/feedback counts are 800/800 for drawer, 1,200/1,200 for handoff and 800/800 for fold. New instrumentation records monotonic publish-to-feedback P50, P95 and maximum software RTT. The archive contains no RTT samples.

The cloud Humble rerun (seed 910) received feedback on all 2,800 commands. Software round-trip P95 was **0.886 ms** for drawer, **0.710 ms** for handoff and **0.770 ms** for fold. The timer covers DDS exchange between two nodes in one process; subsequent physics integration and hardware bus transport are outside that interval. [Cloud task logs](logs/cloud-tabletop-ros.jsonl)

[ROS bridge](openarmx_project/tabletop/ros.py) · [Archived DDS log](logs/tabletop-ros.jsonl) · [Log validator](scripts/benchmarks/check_ros.py)

```bash
source /opt/ros/humble/setup.bash
ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=92 python -m openarmx_project.tabletop.ros > tabletop-ros-run.jsonl
python scripts/benchmarks/check_ros.py tabletop-ros-run.jsonl
```

### OpenArmX V10 forward-position simulation

Run from the repository root using a Humble-compatible Python 3.10 environment with the project requirements, PyYAML, rclpy, std_msgs and sensor_msgs. The adapter checks the pinned upstream controller YAML digest and reads the joint order for both arms.

```bash
source /opt/ros/humble/setup.bash
curl -fL 'https://raw.githubusercontent.com/openarmx/openarmx_ros2/bc45d1a6c8e0474e0530a7ba924ae14c2b43cc5a/openarmx_bringup/config/v10_controllers/openarmx_v10_bimanual_controllers.yaml' -o /tmp/openarmx-v10.yaml
ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=97 MUJOCO_GL=egl python -m openarmx_project.tabletop.v10_ros /tmp/openarmx-v10.yaml
```

Under the namespace `/jobs_tabletop_sim`, the policy publishes `std_msgs/msg/Float64MultiArray` to `left_forward_position_controller/commands` and `right_forward_position_controller/commands`. Each array contains seven arm positions (rad) and one finger position (m). The MuJoCo servo mirrors that position to the second finger and publishes all 18 measured positions on `joint_states` (sensor_msgs/msg/JointState) before the next physics step. For live inspection, use `ros2 topic list -t` in a second Humble shell with the same domain and localhost settings.

All three tasks passed on seed 910, with 800 / 1,200 / 800 paired commands and matching feedback samples. This run exercises the upstream topic and configuration contract with a MuJoCo implementation of the servo. The vendor controller_manager, MoveIt and CAN driver are outside this test. [Adapter](openarmx_project/tabletop/v10_ros.py) · [Per-task measurements](logs/tabletop-v10-ros.jsonl)

### Resumable simulation harness

The rule-based router accepts the three skill names (`drawer`, `handoff`, `fold`), their registered English/Chinese phrases and ordered sequences such as “fold the towel then hand off the block”. Registered aliases match directly. Other clauses use character-bigram similarity against indexed examples; low scores or an insufficient lead over the runner-up reject the plan. SQLite stores the original prompt, seed, plan and accepted observations by run ID. Before each call, the loop retrieves that context and builds a structured request with the completed history, next skill and learned policy instruction. The simulation tool executes that skill through the V10 ROS bridge. Task acceptance and matching feedback counts gate the next checkpoint.

The three single-task benchmark skills each start a fresh MuJoCo scene. Resume continues at the first unfinished skill; an interrupted skill runs again from its initial scene. Use a separate ROS domain for concurrent simulators. From the repo root, download the pinned controller YAML above, then run:

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=97 ROS_LOCALHOST_ONLY=1 MUJOCO_GL=egl
python -m openarmx_project.harness '先抽屉收纳，然后双臂交接，再折毛巾' --run-id workcell-1 --memory workcell.sqlite --controller-yaml /tmp/openarmx-v10.yaml --max-steps 1
python -m openarmx_project.harness --run-id workcell-1 --memory workcell.sqlite --controller-yaml /tmp/openarmx-v10.yaml
python -m unittest discover -s tests -v
python scripts/evaluate_harness.py
```

[Harness](openarmx_project/harness) · [JSONL](logs/tabletop-harness-resume.jsonl)

**Skill execution.** The three recipes call 22 distinct stage tools. Drawer storage uses 9 calls, handoff 14, and folding 9. Tools share the existing learned Cartesian policy head. Each tool combines its stage, the canonical skill instruction and a camera-derived coordinate to output the two arm poses and gripper targets. The stage sequence stays in one MuJoCo scene for the skill. The existing IK and V10 bridge turn those outputs into ROS commands. Every accepted episode records the called tools, matched memory ID, tracking peak, physical events and feedback count.

**Memory and classification.** Qwen Plus generated 396 synthetic Chinese task examples. Of these, 300 are indexed, 48 are reserved for tuning and 48 for testing. Both evaluation splits also include five authored out-of-scope/negative probes. A grid search on validation selected Jaccard score 0.16 and inter-class margin 0.04. Holdout routing accepted 45/48 in-scope examples, rejected all five probes, and made zero wrong assignments. The three abstentions are M324, M332 and M340 (indirect handoff wording). Text examples are routing data; physical observations come from the simulator. [Corpus](openarmx_project/harness/memory.jsonl) · [Evaluation](logs/tabletop-harness-classification.json)

**Detection and recovery.** A Linux supervisor creates a new simulation worker for every attempt. Defaults are three attempts per step, a 180 s wall-clock deadline and 45 s without DDS/inference progress (`--attempts`, `--timeout`, `--stall`). The guard detects arm errors above 0.75 rad sustained for 0.25 simulated seconds. Crashes, failed task predicates, lost feedback, nonfinite output and sustained tracking errors are logged; retries recreate the scene at the recorded seed. Invalid configuration stops the invocation for correction. Inspect the sibling `<memory>.attempts.sqlite` database (table `attempts`) for the step, attempt, fault class, detail and timestamps. Exhausted runs stay stopped; after diagnosis a higher explicit attempt budget permits another try.

**Automatic startup.** The optional user service resumes a configured run when the user manager starts and restarts after an abnormal supervisor exit. Copy the example below, edit absolute paths and the instruction, then enable the unit. Startup before login requires a user manager at boot (for example, systemd lingering). A whole-host freeze requires the host to recover before this service can run.

```bash
mkdir -p ~/.config/systemd/user
cp deploy/aitachi-harness.env.example ~/.config/aitachi-harness.env
# Edit ~/.config/aitachi-harness.env before enabling the unit.
cp deploy/aitachi-harness.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now aitachi-harness.service
journalctl --user -u aitachi-harness.service
```

**Verification.** All three skills passed at seeds 910, 911 and 912 (9/9, 8,400 paired exchanges). Stage outputs were compared with the baseline policy at three camera coordinates. The suite exercises three or more cases per feature group: routing, prompt and memory, stage execution, action validation, acceptance, timeout/crash supervision, retry and restart. A user-service test covered initial activation, forced supervisor death with automatic recovery, and repeat activation of a completed run. [40 test cases](logs/tabletop-harness-tests.txt) · [Nine episode records](logs/tabletop-harness-episodes.jsonl) · [Service recovery](logs/tabletop-harness-systemd.json)

Hardware commissioning still requires camera-to-base and finger calibration, measured force limits, full collision geometry, CAN/ros2_control timing and repeated trials on the target workcell. The refined simulation reduced worst sampled penetration to **0.65 mm** on drawer storage, **0.85 mm** on handoff and **3.31 mm** on the tabbed cloth. Hardware success rates have not been measured here. [Contact diagnostics](results/tabletop/compliance.csv) · [Vendor ROS 2 stack](https://github.com/openarmx/openarmx_ros2)

The executable tabletop benchmark is in [openarmx_project/tabletop](openarmx_project/tabletop). The earlier slider/hinge benchmark and checkpoints are archived separately in [manipulation_lab](manipulation_lab) and [results/bimanual](results/bimanual). The V10 skeleton derives from [OpenArmX Description](https://github.com/openarmx/openarmx_description) and carries its [upstream license](openarmx_project/tabletop/V10-LICENSE).
