---
name: parcel-weigh
description: 上秤，用于把单个桌面轻型纸盒从上料位移至秤台。
---

# 上秤

把纸盒完全放上秤面，待夹爪脱离后由外部秤读取稳定值。

调用包裹工具 `weigh`。按工具 schema 提交取件位置 `上料位`、定位、落点净空、夹持反馈和释放后的目的位置 `秤台`。还须用工位反馈确认 `scale_stable`。可用 `python -m openarmx_project.harness.parcel tools` 查看字段。

以返回的 `action` 选择复查或恢复步骤，参考 `memory.check`。新的观察才能用于下一次检查；单阶段最多提交三次。只有 `success=true` 才推进到下一工序。
