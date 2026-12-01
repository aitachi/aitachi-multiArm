---
name: parcel-express
description: 加急分拣，用于把单个桌面轻型纸盒从分拣台移至加急筐。
---

# 加急分拣

根据已给出的加急标记投递，复核目的筐标识。

调用包裹工具 `express`。按工具 schema 提交取件位置 `分拣台`、定位、落点净空、夹持反馈和释放后的目的位置 `加急筐`。还须用工位反馈确认 `express_bin_confirmed`。可用 `python -m openarmx_project.harness.parcel tools` 查看字段。

以返回的 `action` 选择复查或恢复步骤，参考 `memory.check`。新的观察才能用于下一次检查；单阶段最多提交三次。只有 `success=true` 才推进到下一工序。
