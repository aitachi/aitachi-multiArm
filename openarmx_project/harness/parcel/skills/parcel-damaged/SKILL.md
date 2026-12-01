---
name: parcel-damaged
description: 破损隔离，用于把单个桌面轻型纸盒从分拣台移至破损隔离格。
---

# 破损隔离

根据已确认的外包装破损标记，选取仍可稳定夹持的封闭纸盒。

调用包裹工具 `damaged`。按工具 schema 提交取件位置 `分拣台`、定位、落点净空、夹持反馈和释放后的目的位置 `破损隔离格`。还须用工位反馈确认 `isolated_from_outbound`。可用 `python -m openarmx_project.harness.parcel tools` 查看字段。

以返回的 `action` 选择复查或恢复步骤，参考 `memory.check`。新的观察才能用于下一次检查；单阶段最多提交三次。只有 `success=true` 才推进到下一工序。
