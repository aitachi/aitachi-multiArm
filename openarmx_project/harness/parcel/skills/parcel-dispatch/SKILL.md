---
name: parcel-dispatch
description: 出库集包，用于把单个桌面轻型纸盒从复核台移至发运周转箱。
---

# 出库集包

将复核通过的纸盒放入指定发运周转箱，确认箱口无阻挡。

调用包裹工具 `dispatch`。按工具 schema 提交取件位置 `复核台`、定位、落点净空、夹持反馈和释放后的目的位置 `发运周转箱`。还须用工位反馈确认 `dispatch_tote_confirmed`。可用 `python -m openarmx_project.harness.parcel tools` 查看字段。

以返回的 `action` 选择复查或恢复步骤，参考 `memory.check`。新的观察才能用于下一次检查；单阶段最多提交三次。只有 `success=true` 才推进到下一工序。
