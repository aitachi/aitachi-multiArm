# OpenArmX 双臂多任务原型

实物照片可读到 OpenArmX。开发方是成都长数机器人有限公司，具体实物出厂版本和工厂需要铭牌确认。官方导航列出的办公/联络地址在天津，地址本身不能确定这台实物的制造地。

- [产品及仓库索引](https://github.com/openarmx/openarmx)
- [URDF、Xacro 与网格](https://github.com/openarmx/openarmx_description)
- [ROS 2、CAN、MoveIt 2](https://github.com/openarmx/openarmx_ros2)
- [LeRobot、示教与模型接口](https://github.com/openarmx/openarmx_vla)
- [双臂主从遥操作](https://github.com/openarmx/openarmx_teleop_bimanual)

上游 V10 ROS 2 路径为 openarmx_bringup → ros2_control/OpenArmX_v10HW → openarmx_can。运动规划配置在 openarmx_bimanual_moveit_config。官方 fake hardware 启动入口为 `ros2 launch openarmx_bringup openarmx.bimanual.launch.py use_fake_hardware:=true`，需要按官方仓库固定配套 description 和依赖，再通过 `--show-args` 确认版本参数。上游许可证须分别核验，第三方代码由链接获取。

本仓库实验用双执行器接触滑块与折页铰链，对应抽屉往返、交接对位与折叠铰接三个子问题。折叠代理为刚性铰链，完整毛巾任务需要柔性布料与夹持验证。真机抽屉还需要双指夹住牵引片，随后拉出，另一臂入屉并退出后才允许关闭。

```sh
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m manipulation_lab.run bimanual
.venv/bin/python -m manipulation_lab.infer bimanual '向正方向操作'
source /opt/ros/humble/setup.bash
ROS_LOCALHOST_ONLY=1 ROS_DOMAIN_ID=88 .venv/bin/python -m openarmx_project.ros_sim
```

ROS 2 试验用两个节点通过 JointTrajectory 和 JointState 往返。策略观察由同进程仿真环境提供，控制消息经 DDS。结果在 logs/ros2.json。v10_trajectory.py 可以构造官方七关节命名的轨迹，并根据调用方提供的标定限位校验；该接口只构造消息。已验证的是本地 Humble 仿真节点链路和消息格式。厂商 ros2_control/CAN、MoveIt 规划、硬件标定以及整机安全验收需要在目标机台完成。

## 官方 V10 模型步进

```sh
curl -fL https://raw.githubusercontent.com/openarmx/openarmx_description/6.0_basic/urdf/robot/openarmx_robot.urdf -o /tmp/openarmx-v10.urdf
.venv/bin/python openarmx_project/official_model.py /tmp/openarmx-v10.urdf
```

保留上游惯量和关节参数，移除网格并设零重力，验证 14 关节在独立的 MuJoCo 位置伺服中跟踪微小目标变化。日志见 `logs/openarmx-model.json`，此运行没有校验整机碰撞。

## V10 双臂桌面任务与复验

从本仓库根目录运行。tabletop/v10_skeleton.xml 由上文的官方展开 URDF 经 MuJoCo 导出，输入 SHA-256 见 logs/openarmx-urdf-sha256.txt。保留 V10 运动链、惯量和限位，scene.py 添加碰撞近似、位置伺服、照明、相机与工装。仿真步长 2 ms；左、右臂各 7 个转动关节和 2 个滑动指节。OpenArmX 源模型归原作者所有。代码与照片中的实物版本仍需铭牌和标定对应。

| 任务 | 双臂分工 | 评分 |
|---|---|---|
| 抽屉收纳 | 左臂双指夹牵引头拉出，右臂持物入屉、张爪、垂直退出 | 双指接触持续、抽屉开度、屉底支撑、物块包围盒完全入屉、终态静止 |
| 悬空交接 | 左臂抬起长方块，右臂自上接近另一端，双臂同时夹持后左臂退出 | 空中重叠接触、右臂独立运输、目标区桌面稳定支撑 |
| 柔性方巾单次对折 | 两臂分别夹住同边两角的缝制抓片，揭起、翻边、铺下、松手 | 49 节点柔性面，两个角点抬升、边沿与三行镜像节点重合度、远边位移和最终高度 |

```bash
export MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1
.venv/bin/python -m openarmx_project.tabletop.run --profile raised_tabs --out results/tabletop/refined --seeds 3 --video
.venv/bin/python -m openarmx_project.tabletop.run --seeds 8
.venv/bin/python -m openarmx_project.tabletop.compliance
.venv/bin/python -m openarmx_project.tabletop.language
.venv/bin/python -m openarmx_project.tabletop.language --instruction '左手把物块递给右手'
.venv/bin/python -m openarmx_project.tabletop.grasp_rl --workers 2
.venv/bin/python -m openarmx_project.tabletop.calibration --workers 2
source /opt/ros/humble/setup.bash
ROS_DOMAIN_ID=92 ROS_LOCALHOST_ONLY=1 .venv/bin/python -m openarmx_project.tabletop.ros
.venv/bin/python -m openarmx_project.tabletop.audit
```

训练与消融的物理配置为 standard；refined 视频用更硬的接触参数，布料使用 raised_tabs 工装。两个 RL 模块均支持在**同一代码、模型与参数**下用 --resume 继续未写完的确定性回合。语言基线只学受控词表的阶段目标和终止位。夹持 RL 在两个决策时刻选择开度，第二次读取两侧法向力。ROS 2 仅用 /jobs_tabletop_sim 话题。视频依赖 Pillow、Noto CJK 字体和 FFmpeg。验证程序依赖 ffprobe。仿真自碰撞、真实布料材料参数、相机遮挡、厂商 ros2_control 和 CAN 时序仍需独立验收。

V10 双臂位置控制话题、任务 Harness、验证记录和启动命令见[中文运行说明](../README.zh-CN.md#openarmx-v10-双臂位置控制仿真)。
