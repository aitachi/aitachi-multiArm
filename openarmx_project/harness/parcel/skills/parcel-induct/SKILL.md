---
name: parcel-induct
description: 入站上料，用于把单个桌面轻型纸盒从接收台移至上料位。
---

# 入站上料

确认接收台上只选中一个纸盒，并给下一道工序留出上料空间。

调用包裹工具 `induct`。按工具 schema 提交取件位置 `接收台`、定位、落点净空、夹持反馈和释放后的目的位置 `上料位`。还须用工位反馈确认 `infeed_slot_occupied`。可用 `python -m openarmx_project.harness.parcel tools` 查看字段。

以返回的 `action` 选择复查或恢复步骤，参考 `memory.check`。新的观察才能用于下一次检查；单阶段最多提交三次。只有 `success=true` 才推进到下一工序。
