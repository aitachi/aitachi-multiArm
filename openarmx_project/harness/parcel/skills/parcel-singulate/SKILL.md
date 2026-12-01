---
name: parcel-singulate
description: 单件分离，用于把单个桌面轻型纸盒从疏排区移至单件格。
---

# 单件分离

选取与邻件已有夹爪间隙的一件，确认其余纸盒留在疏排区。

调用包裹工具 `singulate`。按工具 schema 提交取件位置 `疏排区`、定位、落点净空、夹持反馈和释放后的目的位置 `单件格`。还须用工位反馈确认 `one_carton_in_slot`。可用 `python -m openarmx_project.harness.parcel tools` 查看字段。

以返回的 `action` 选择复查或恢复步骤，参考 `memory.check`。新的观察才能用于下一次检查；单阶段最多提交三次。只有 `success=true` 才推进到下一工序。
