---
name: parcel-returns
description: 退件分流，用于把单个桌面轻型纸盒从分拣台移至退件筐。
---

# 退件分流

根据退件标记放入退件筐，确认与待发件分隔。

调用包裹工具 `returns`。按工具 schema 提交取件位置 `分拣台`、定位、落点净空、夹持反馈和释放后的目的位置 `退件筐`。还须用工位反馈确认 `returns_bin_confirmed`。可用 `python -m openarmx_project.harness.parcel tools` 查看字段。

以返回的 `action` 选择复查或恢复步骤，参考 `memory.check`。新的观察才能用于下一次检查；单阶段最多提交三次。只有 `success=true` 才推进到下一工序。
