---
name: parcel-small-bin
description: 小件分拣，用于把单个桌面轻型纸盒从分拣台移至小件筐。
---

# 小件分拣

根据已有小件标记投筐，确认纸盒未挂在筐沿。

调用包裹工具 `small_bin`。按工具 schema 提交取件位置 `分拣台`、定位、落点净空、夹持反馈和释放后的目的位置 `小件筐`。还须用工位反馈确认 `small_bin_contains_carton`。可用 `python -m openarmx_project.harness.parcel tools` 查看字段。

以返回的 `action` 选择复查或恢复步骤，参考 `memory.check`。新的观察才能用于下一次检查；单阶段最多提交三次。只有 `success=true` 才推进到下一工序。
