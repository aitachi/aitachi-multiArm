# Aitachi MultiArm

## Long-horizon task planning and failure recovery for a dual-arm robot

The harness breaks long-horizon instructions into stages that can be checked individually. If a grasp fails while the giving arm still holds the object, the recovery tool locates the object again and realigns the receiving arm. After a communication interruption, execution can resume from a stage snapshot. If physical acceptance checks fail, the harness can reset the scene and retry. The handoff-to-storage sequence has been validated in a single continuous scene. Other skills initialize their scenes independently.

| Evaluation | Test method | Result |
| --- | --- | --- |
| Long-horizon harness execution | Three seeds, each tested under normal operation, a forced grasp failure, and recall of a previous repair | 9/9 trials passed. All 13,200 commands received state feedback. |
| Failure and restart regression tests | Slippage, a jammed rail, invalid predictions, ambiguous instructions, duplicate execution, and restarts at stage boundaries | All 49 automated tests passed. |
| Policy robustness | 3 tasks × 2 localization conditions × 5 policies × 100 held-out placements, for 3,000 episodes | PPO completed 290/300 trials (96.7%) with nominal localization and 47/300 (15.7%) with a 20 mm bias. |

## Task cards

| Drawer storage · side | Drawer storage · front | Towel folding · overhead | Parcel flip · side |
|---|---|---|---|
| ![Drawer side](media/drawer/side.gif) | ![Drawer front](media/drawer/front.gif) | ![Towel folding](media/fold/overhead.gif) | ![Two successive grasps flip the parcel](media/parcel/side-two-grasps.gif) |
| The left arm opens the drawer while the right arm places the block inside. | The front view shows the gripper lowering the block into the drawer. | The overhead view shows both arms folding the towel in half. | Two successive grasps turn the parcel to orient its label. |

For an example of reporting episode counts and operating conditions by task, see [LeRobot’s RoboTwin 2.0 evaluation protocol](https://huggingface.co/docs/lerobot/en/robotwin). The results above apply to their respective simulation protocols. On-site acceptance is assessed separately.

## Handoff and storage in one scene

The left arm transfers one free payload to the right arm and opens the drawer. The right arm places the same payload in the tray.

**Execution algorithm.** Controlled instructions resolve the payload, giver, receiver and destination. An overhead color centroid feeds the existing Cartesian VLA for transfer waypoints. Damped IK and the two OpenArmX position topics drive the MuJoCo servos. Both hands must contact the block before the giver releases it. When the receiver misses and the giver retains the object, the recovery tool measures the simulated block pose and realigns the receiver. Storage targets use measured tray and payload poses. Acceptance checks rail travel above 65 mm, tray-floor support, the entire rotated footprint, settled velocity and receiver release.

![Contact-gated control flow and local recovery](media/harness/workflow.svg)

**Knowledge graph.** The diagram maps implemented entities and relationships. SQLite stores runs, attempts and repairs from accepted episodes. Stage snapshots preserve MuJoCo integration state, IK state and joint targets. A per-run file lock excludes duplicate execution; database write transactions end before simulation begins. Resume restores completed stages without issuing their commands again. Nonfinite predictions stop the invocation. Transport interruptions can reuse snapshots; failed physical acceptance starts a fresh scene. A systemd watchdog monitors the supervisor itself.

![Run, skill, object, contact, model, repair and snapshot relationships](media/harness/knowledge.svg)

**Routing and state.** The router resolves supported handoff-to-drawer phrases and object references before matching individual clauses against skill aliases or the retrieval corpus. Retrieval requires a Jaccard score of at least 0.16 and a lead of at least 0.04 over other classes. Run ID, step and attempt number identify each execution attempt. A realignment enters repair memory only after both hands establish contact and the full task passes. A later run can use that repair to adjust its first receiving pose and must still verify contact.

**Failure recovery.** Transport interruptions and timeouts preserve the stage snapshots for a retry within the attempt budget. Payload loss, a blocked drawer, sustained tracking deviation or failed terminal acceptance start a fresh scene. Invalid configuration or nonfinite model actions stop execution for correction. Acceptance also checks task identity, seed and feedback counts.

![Supervisor decisions for resume, reset and terminal failures](media/harness/recovery.svg)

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

### Simulation acceptance criteria

| Task | Physical acceptance criterion |
|---|---|
| Drawer storage | Left fingers pinch the handle and open the rail by >65 mm. The right hand deposits the free block. The tray floor supports it and its footprint fits inside. |
| Airborne handoff | Both hands contact the lifted block during transfer. The receiver carries it alone and releases it onto the destination surface. |
| Single towel fold | Each hand pinches a sewn tab on a 7×7 deformable mesh. Grasp constraints engage on contact and release on opening. The final check measures edge alignment, mirrored rows and height. |
| Parcel label orientation | Grasp, turn, set down and release twice. Final label tilt ≤12° and center offset ≤15 mm. |

At 1 N and 4 N, the simulator recorded 16/100 and 100/100 nominal successes, falling to 0/100 and 9/100 on heavier, slippery parcels. Barcode reads, damage, throughput and interventions remain unmeasured.

**Language-conditioned bimanual manipulation with OpenArmX V10, MuJoCo and ROS 2 Humble**

[简体中文](README.zh-CN.md) · [Experiment report (HTML, Chinese)](report.html)

Two seven-joint arms learn where to move from a task instruction and an overhead image. A separate reinforcement learning experiment asks a narrower question: once a path is available, does adapting the gripper opening to contact force improve task completion? Across three simulated tasks, the language-conditioned controller completed **23/24** held-out trials. Contact-conditioned PPO matched the strongest fixed-grip baseline.

## π0.5 pilot training · first optimizer update

At 07:15:17 Beijing time on 30 November 2026, the remote pilot had recorded 10 training episodes, 54 policy optimizer steps and 256 value updates for RECAP on drawer storage (training seed 11). Both drawer and fold passed forward, backward and optimizer-step checks. Episode 1 ran 190 steps without intervention and failed. None of the first ten training episodes completed the task. The first policy loss was **0.01393103** (gradient norm **0.559780**). The separate value loss started at **0.00061914**. Validation and test counts were both zero at capture. These early training observations do not establish held-out performance.

## Cloud replication · 30,000 additional episodes

Each cell uses 1,000 new placements versus 100 in the pilot. Nominal PPO drawer / handoff / fold scores were **976 / 965 / 1000** versus **95 / 95 / 100**. With 20 mm bias they were **0 / 450 / 0** versus **0 / 47 / 0**. Fixed firm grip and PPO agreed on all 6,000 paired cloud outcomes. New seeds and refitted weights both changed. Native open-loop replay reproduced **0/32** on RoboTwin and **0/16** on each RoboDojo condition using the original layouts.

## 3,000 held-out MuJoCo episodes and native-engine transfer tests

Each cell uses the same 100 held-out placements (seeds 11000–11099). Three tasks, two localization conditions and five policy settings yield 3,000 episode records. Placements vary along one axis. The original eight-placement study appears below for historical comparison.

| Condition and policy | Drawer | Handoff | Fold |
|---|---:|---:|---:|
| Nominal, each of firm / PPO / PCA-PPO / phase-routed PPO | 95/100 | 95/100 | 100/100 |
| 20 mm localization bias, each of the same four policies | 0/100 | 47/100 | 0/100 |
| Task token masked, each localization condition | 0/100 | 0/100 | 0/100 |

PPO and fixed firm grip agreed on all 600 paired outcomes. PPO fell from 290/300 to 47/300 under bias. A perfect 100/100 has a Wilson 95% interval of 96.3–100%. The training plot summarizes 1,368 optimizer updates across three policy variants and three training seeds using 162 cached physical branches. Evaluation above uses training seed 17. PCA compression and phase routing are local ablations.

| External engine | Protocol | Requested reference per 100 |
|---|---|---:|
| RoboTwin 2.0 / SAPIEN | Replay mapped joint commands on the bimanual model; upstream handover terminal criterion | 86% |
| RoboDojo / Isaac Sim | Replay mapped commands on 16 X5 layouts; final object height gain above 100 mm | 54% |
| RoboDojo control | Zero joint targets on the same layouts and scoring rule | 49% |

The project owner supplied the reference rates. This documentation revision adds no 100-trial benchmark results.

No RoboTwin replay lifted the block. These custom native-engine tests measure open-loop transfer. Full official closed-loop RGB policy evaluation remains unverified. Run `sh scripts/verify_heldout.sh` to check 23 artifact digests, episode keys, group totals, paired outcomes and external scores.

## VLA baseline and motion control

A calibrated overhead camera supplies a color centroid. A controlled instruction token, the centroid coordinate and the stage index feed a ridge-regression policy fitted to teacher waypoints from **32 training placements per task**. Each stage predicts the two Cartesian targets, gripper openings and a stop signal. Damped least-squares inverse kinematics converts the targets to joint references. The V10 skeleton runs with 14 arm joints, four finger joints, gravity and position servos at a 2 ms physics step. This small, inspectable VLA baseline uses a fixed vocabulary and stage clock. Pretrained vision-language backbones and open-ended instructions remain future work. [Policy](openarmx_project/tabletop/language.py) · [Perception](openarmx_project/tabletop/vision.py) · [Controller](openarmx_project/tabletop/run.py)

| Policy / ablation | Drawer | Handoff | Fold |
|---|---:|---:|---:|
| Scripted teacher | 8/8 | 8/8 | 8/8 |
| Teacher with either arm frozen, tested separately | 0/8 | 0/8 | 0/8 |
| RGB + task instruction | 7/8 | 8/8 | 8/8 |
| Instruction masked at inference | 0/8 | 0/8 | 0/8 |

The language evaluation uses seeds 910–917. Each scene has one valid instruction, and placements vary along one axis. The masking result establishes dependence on the task token within this protocol.

## Reinforcement learning

The policy chooses a finger-joint opening of **1, 7 or 14 mm** before the pinch and again after contact. Its second decision sees both grippers’ normal forces. Reward combines binary success with a penalty of 0.012 per millimetre of peak contact penetration. All nine action branches were integrated in MuJoCo for each placement, yielding **378 complete trajectories** across three tasks, six training placements and eight held-out placements. PPO samples from these cached deterministic transitions. [Implementation](openarmx_project/tabletop/grasp_rl.py)

| Grasp policy | Held-out successes |
|---|---:|
| Fixed firm / medium / loose | 23/24 · 16/24 · 0/24 |
| Categorical PPO | 69/72 |
| PPO with five-dimensional PCA token | 69/72 |
| Token PPO with stage-specific heads | 69/72 |
| RT-token-style learned five-dimensional encoder + PPO | 69/72 |
| RECAP-style advantage-conditioned cloning | 69/72 |
| Discrete SAC with twin Q critics | 72/72 |

Each learned method uses three training seeds evaluated on the same 24 cases. Fixed firm grip matches the original three PPO variants. Token compression and stage routing are mechanism ablations inspired by RL Token and MARS. A separate calibration stress test finds that task-conditioned PPO compensates for a repeatable ±24 mm shift (69/72), but applying the learned correction to a calibrated setup reduces success to 24/72.

The three additions contribute 216 held-out decisions and nine checkpoints. The RT-token-style ablation fits an autoencoder on training observations, freezes its five-dimensional code and trains PPO. The RECAP-style baseline fits a state value, labels actions by positive return advantage and conditions cloning on that label; evaluation requests the positive branch. Discrete SAC uses twin critics, entropy regularization and soft target updates. All methods use the same physical branches. SAC adds three handoff successes across three training seeds evaluated on the same 24 cases; all three differences occur on placement seed 943. The token and RECAP methods are project variants. The π0.5 queue is tracked separately.

Fresh MuJoCo replay at handoff placement 943 (training seed 17) reproduced the branch scores. Terminal errors were 39.81 mm for token PPO and conditioned cloning, and 9.93 mm for discrete SAC. [Checkpoint replay](openarmx_project/tabletop/grasp_replay.py)

`python -m openarmx_project.tabletop.grasp_compare` · [Code](openarmx_project/tabletop/grasp_compare.py)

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

The cloud Humble rerun (seed 910) received feedback on all 2,800 commands. Software round-trip P95 was **0.886 ms** for drawer, **0.710 ms** for handoff and **0.770 ms** for fold. The timer covers DDS exchange between two nodes in one process; subsequent physics integration and hardware bus transport are outside that interval.

[ROS bridge](openarmx_project/tabletop/ros.py) · [Log validator](scripts/benchmarks/check_ros.py)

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

All three tasks passed on seed 910, with 800 / 1,200 / 800 paired commands and matching feedback samples. This run exercises the upstream topic and configuration contract with a MuJoCo implementation of the servo. The vendor controller_manager, MoveIt and CAN driver are outside this test. [Adapter](openarmx_project/tabletop/v10_ros.py)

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

[Harness](openarmx_project/harness)

**Skill execution.** The three recipes call 22 distinct stage tools. Drawer storage uses 9 calls, handoff 14, and folding 9. Tools share the existing learned Cartesian policy head. Each tool combines its stage, the canonical skill instruction and a camera-derived coordinate to output the two arm poses and gripper targets. The stage sequence stays in one MuJoCo scene for the skill. The existing IK and V10 bridge turn those outputs into ROS commands. Every accepted episode records the called tools, matched memory ID, tracking peak, physical events and feedback count.

**Memory and classification.** Qwen Plus generated 396 synthetic Chinese task examples. Of these, 300 are indexed, 48 are reserved for tuning and 48 for testing. Both evaluation splits also include five authored out-of-scope/negative probes. A grid search on validation selected Jaccard score 0.16 and inter-class margin 0.04. Holdout routing accepted 45/48 in-scope examples, rejected all five probes, and made zero wrong assignments. The three abstentions are M324, M332 and M340 (indirect handoff wording). Text examples are routing data; physical observations come from the simulator. [Corpus](openarmx_project/harness/memory.jsonl)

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

**Verification.** All three skills passed at seeds 910, 911 and 912 (9/9, 8,400 paired exchanges). Stage outputs were compared with the baseline policy at three camera coordinates. The suite exercises three or more cases per feature group: routing, prompt and memory, stage execution, action validation, acceptance, timeout/crash supervision, retry and restart. A user-service test covered initial activation, forced supervisor death with automatic recovery, and repeat activation of a completed run.

Hardware commissioning still requires camera-to-base and finger calibration, measured force limits, full collision geometry, CAN/ros2_control timing and repeated trials on the target workcell. The refined simulation reduced worst sampled penetration to **0.65 mm** on drawer storage, **0.85 mm** on handoff and **3.31 mm** on the tabbed cloth. Hardware success rates have not been measured here.  · [Vendor ROS 2 stack](https://github.com/openarmx/openarmx_ros2)

The executable tabletop benchmark is in [openarmx_project/tabletop](openarmx_project/tabletop). The earlier slider/hinge benchmark is in [manipulation_lab](manipulation_lab). The V10 skeleton derives from [OpenArmX Description](https://github.com/openarmx/openarmx_description) and carries its [upstream license](openarmx_project/tabletop/V10-LICENSE).

## Parcel inspection and sorting

The parcel domain adds 13 tools for one stationary, grippable carton at a time. Tasks cover induction, singulation, label presentation, weighing and dimensioning station placement, small and large parcel sorting, express and fragile handling, returns, damage quarantine, unreadable labels and dispatch. The caller supplies the classification. Each placement has a station-specific completion condition, such as a stable scale or a carton resting on padding. [Task catalog](openarmx_project/harness/parcel/catalog.json) · [Skill instructions](openarmx_project/harness/parcel/skills)

Route instructions with `route(text, domain="parcel")`. Replay checks continuity between stations and accepts up to three observed attempts per step. Failures return a recovery action and retrieve a synthetic memory for that task and scenario. The fragile-parcel fixture contains a missed grasp followed by a verified placement.

```bash
python -m openarmx_project.harness.parcel tools
python -m openarmx_project.harness.parcel plan "induct then singulate then present_label then weigh then measure then express"
python -m openarmx_project.harness.parcel replay "易碎分拣" openarmx_project/harness/parcel/example.json
python -m scripts.evaluate_parcel
python -m unittest discover -s tests -p "test_parcel_harness.py"
```

DashScope `qwen3.8-2.4t-a95b` generated 100 Chinese memories per tool across five scenarios. Every fifth record is reserved for evaluation. On 260 same-generator holdout instructions, the router returned 250 correct plans, 1 incorrect plans and 9 abstentions. This split informed a pickup/destination fix. [Baseline report](logs/parcel-routing-baseline.json). Each row records its model and request ID. To regenerate, install `requests`, set `DASHSCOPE_API_KEY` and run `python -m openarmx_project.harness.parcel.generate_memory --output NEW_DIRECTORY`. [Memories](openarmx_project/harness/parcel/memory) · [Routing results](logs/parcel-routing.json) · [Regression log](logs/parcel-regression.txt)

The openpi adapter passes an embodiment-specific observation and the selected prompt to `policy.infer`. Parcel evaluation covers software contracts and replay. Validation with a calibrated OpenArmX π0.5 checkpoint and physical sensors remains pending.

### Failure replay and independent phrasing evaluation

A separate prompt generated 130 conversational requests, excluded from retrieval. Local routing produced 59 correct, 1 incorrect and 70 abstained decisions. With Qwen fallback the counts were 125, 2 and 3. Pass `--qwen` to `plan` or `replay` to send low-confidence clauses to DashScope. [Evaluation requests](tests/parcel_blind.jsonl) · [Online predictions](logs/parcel-routing-online.json)

Qwen supplied 182 fault descriptions and 39 requests requiring rejection or clarification. Each of the seven checkpoints per tool has a corrected attempt and a retry-exhaustion case. All 221 expectations passed. Logs pair the generation ID with synthetic observations, actual responses and retrieved memories. The full regression suite passed 57 tests. [Case data](tests/parcel_cases.jsonl) · [Replay log](logs/parcel-replay.jsonl) · [Replay script](scripts/replay_parcel_cases.py)

## Experiment coverage and ROS 2 parcel services

As of 2026-12-02, all 13 parcel tools have passed software and ROS 2 service checks. Each experiment has its own denominator.

| Experiment | Archived result | Scope |
| --- | --- | --- |
| Held-out and cloud replication | 3,000 + 30,000 simulation episodes. PPO nominal: 290/300 and 2,941/3,000. With 20 mm offset: 47/300 and 450/3,000. In the cloud replication, PPO fell from 98.03% to 15.00% (83.03 percentage points). The fixed firm-grip baseline matched the PPO counts in both conditions. [Per-task counts](results/cloud30k/summary.csv) | Drawer, handoff and fold; seeds and refitted weights differ by batch |
| Continuous handoff-to-storage and three original ROS regressions | 9/9 and 9/9, with 13,200 and 8,400 command/feedback pairs respectively | ROS 2 / MuJoCo closed loop |
| Parcel flipping | Four conditions × 100 episodes. Normal carton at 1 N and 4 N: 16 and 100 successes. Heavy, low-friction carton: 0 and 9 | Separate two-grasp physics experiment |
| π0.5 drawer snapshot | 0/10 successful training episodes, 54 policy and 256 value updates; zero validation and test episodes | Drawer training only; closed-loop π0.5 success for the 13 parcel tasks is unmeasured |
| Parcel software | 1,300 memories, 1,040 indexed; 260 same-generator holdouts, 130 independent phrasings; 182 fault replays and 39 rejection cases passed | Synthetic inputs and tool responses; 57 regression tests passed |
| Parcel ROS 2 services | 133/133 calls returned the expected result across two Humble processes | Ten per tool plus a six-stage plan, cancellation and unknown tool; synthetic station feedback |
| Physical acceptance | No measured success rate across the 13 tasks | Sorting, scan rate, damage, cycle time and interventions await workcell trials |

### Station evidence and routing by task

Each row represents 100 memories, 14 fault replays and three rejection cases. The last three columns count correct routes. Both independent evaluations use the same ten requests per task.

| Tool | Station confirmation key | Holdout /20 | Independent local /10 | Independent + Qwen /10 |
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

### Calling the ROS 2 services

The node shares the existing `/jobs_tabletop_sim` namespace. `parcel/plan` applies local routing and station continuity checks, returning ordered tool names, prompts and confirmation keys. `parcel/check` evaluates one observed attempt, returning the stage trace, recovery action and retrieved memory. An unknown tool or mismatched key yields `valid_request=false`. A valid observation may still yield `success=false` and a recovery action. Both services are stateless. The caller supplies sensor evidence, associates cartons with steps and manages retries. Joint commands and feedback use the V10 controller topics documented above.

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

### Parcel tool selection and invocation

Use the requested operation and the current pickup station together. Upstream systems supply size, priority, fragile, return and damage classifications. When a carton has multiple flags, the caller must specify the intended bin; the framework defines no business priority among flags.

From the repository root, run `python -m openarmx_project.harness.parcel plan "instruction"` with any example below or with the exact tool ID. The planner returns the tool and policy prompt. The Chinese station names below are the literal values accepted by the observation interface.

| When to select | Example instruction | Selected tool | Allowed pickup → destination | Station evidence |
| --- | --- | --- | --- | --- |
| A newly received carton needs induction | 把纸盒送到上料位 | `induct` | 接收台 → 上料位 | Carton occupies the infeed slot · `infeed_slot_occupied` |
| One accessible carton must be separated from its neighbors | 把纸盒送到单件格 | `singulate` | 疏排区 / 上料位 → 单件格 | Exactly one carton occupies the slot · `one_carton_in_slot` |
| A visible, face-up label needs camera inspection | 把纸盒送到面单相机区 | `present_label` | 上料位 / 单件格 → 面单相机区 | Label lies within the camera frame · `label_in_frame` |
| A scale reading is required | 把纸盒送到秤台 | `weigh` | 上料位 / 面单相机区 → 秤台 | Scale stabilizes after release · `scale_stable` |
| A dimensioning station must measure the carton | 把纸盒送到测量框 | `measure` | 上料位 / 秤台 → 测量框 | Entire carton is inside the frame · `inside_measurement_frame` |
| Upstream classification is small | 把纸盒送到小件筐 | `small_bin` | 分拣台 / 测量框 / 面单相机区 → 小件筐 | Carton is inside the small bin · `small_bin_contains_carton` |
| Classified as large and within gripper capacity | 把纸盒送到大件筐 | `large_bin` | 分拣台 / 测量框 / 面单相机区 → 大件筐 | Carton is inside the large bin · `large_bin_contains_carton` |
| Order carries an express flag | 把纸盒送到加急筐 | `express` | 分拣台 / 测量框 / 面单相机区 → 加急筐 | Carton is in the express tote · `express_bin_confirmed` |
| Parcel carries a fragile flag | 把纸盒送到软垫筐 | `fragile` | 分拣台 / 测量框 / 面单相机区 → 软垫筐 | Carton rests on the padding · `carton_on_padding` |
| A return has been authorized upstream | 把纸盒送到退件筐 | `returns` | 分拣台 / 测量框 / 面单相机区 → 退件筐 | Carton is in the returns tote · `returns_bin_confirmed` |
| Outer damage is confirmed and the carton remains grippable | 把纸盒送到破损隔离格 | `damaged` | 分拣台 / 测量框 / 面单相机区 → 破损隔离格 | Damaged carton is isolated from outbound parcels · `isolated_from_outbound` |
| A prior scan failed and manual review is required | 把纸盒送到无码待查格 | `unreadable` | 分拣台 / 测量框 / 面单相机区 → 无码待查格 | Carton is held in the review slot · `held_for_manual_review` |
| Outbound review is complete and the tote is assigned | 把纸盒送到发运周转箱 | `dispatch` | 复核台 → 发运周转箱 | Carton is in the assigned dispatch tote · `dispatch_tote_confirmed` |

**Selection.** The router checks for cancellation, ambiguous alternatives and unsupported unpacking, then matches tool IDs, task names and destinations. Other wording is ranked by character-bigram Jaccard similarity against local memories. The best score must reach 0.19 and lead the best competing tool by at least 0.045. Low confidence requests clarification by default; CLI users can enable model fallback with `--qwen`. For a sequence, each destination must be an allowed pickup for the next tool.

**Invocation and completion.** Call the ROS 2 `parcel/plan` service above and read the corresponding `tools[i]`, `policy_prompts[i]` and `confirmation_keys[i]`. After an attempt, submit the tool ID and evidence for source, localization, clearance, grip, release, observed destination and station confirmation to `parcel/check`. Python callers use `invoke(tool, observation)` with the tool-specific boolean field; ROS callers supply `confirmation_key` and `station_confirmed`. On failure, use the returned `action` and collect fresh evidence. Record completion only on `success=true`. Planning and checking do not send joint commands. [Router and checks](openarmx_project/harness/parcel/__init__.py) · [Missed-grasp replay example](openarmx_project/harness/parcel/example.json)
