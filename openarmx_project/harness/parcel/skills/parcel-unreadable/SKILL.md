---
name: parcel-unreadable
description: 无码暂存，用于把单个桌面轻型纸盒从分拣台移至无码待查格。
---

# 无码暂存

使用上游读码失败标记，将纸盒置于待查格供人工核验。

调用包裹工具 `unreadable`。按工具 schema 提交取件位置 `分拣台`、定位、落点净空、夹持反馈和释放后的目的位置 `无码待查格`。还须用工位反馈确认 `held_for_manual_review`。可用 `python -m openarmx_project.harness.parcel tools` 查看字段。

以返回的 `action` 选择复查或恢复步骤，参考 `memory.check`。新的观察才能用于下一次检查；单阶段最多提交三次。只有 `success=true` 才推进到下一工序。
