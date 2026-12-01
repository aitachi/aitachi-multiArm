---
name: parcel-large-bin
description: 大件分拣，用于把单个桌面轻型纸盒从分拣台移至大件筐。
---

# 大件分拣

根据已有大件标记投筐。纸盒仍须处于夹具的重量和开度范围内。

调用包裹工具 `large_bin`。按工具 schema 提交取件位置 `分拣台`、定位、落点净空、夹持反馈和释放后的目的位置 `大件筐`。还须用工位反馈确认 `large_bin_contains_carton`。可用 `python -m openarmx_project.harness.parcel tools` 查看字段。

以返回的 `action` 选择复查或恢复步骤，参考 `memory.check`。新的观察才能用于下一次检查；单阶段最多提交三次。只有 `success=true` 才推进到下一工序。
