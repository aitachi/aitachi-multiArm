---
name: parcel-measure
description: 量方，用于把单个桌面轻型纸盒从上料位移至测量框。
---

# 量方

将纸盒置于测量框内，避免边缘遮挡。由外设获取三边尺寸。

调用包裹工具 `measure`。按工具 schema 提交取件位置 `上料位`、定位、落点净空、夹持反馈和释放后的目的位置 `测量框`。还须用工位反馈确认 `inside_measurement_frame`。可用 `python -m openarmx_project.harness.parcel tools` 查看字段。

以返回的 `action` 选择复查或恢复步骤，参考 `memory.check`。新的观察才能用于下一次检查；单阶段最多提交三次。只有 `success=true` 才推进到下一工序。
