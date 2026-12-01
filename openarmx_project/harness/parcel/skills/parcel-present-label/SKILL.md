---
name: parcel-present-label
description: 面单复核，用于把单个桌面轻型纸盒从上料位移至面单相机区。
---

# 面单复核

选择面单朝上的纸盒，保持朝向并将面单置于相机视野中央。读码结果由相机提供。

调用包裹工具 `present_label`。按工具 schema 提交取件位置 `上料位`、定位、落点净空、夹持反馈和释放后的目的位置 `面单相机区`。还须用工位反馈确认 `label_in_frame`。可用 `python -m openarmx_project.harness.parcel tools` 查看字段。

以返回的 `action` 选择复查或恢复步骤，参考 `memory.check`。新的观察才能用于下一次检查；单阶段最多提交三次。只有 `success=true` 才推进到下一工序。
