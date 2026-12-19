# MY-RADAR-001A 产业情报与推荐逻辑专项

> 负责人：产业深度 Agent。状态：首版纯逻辑/数据契约/真实样本评估已完成，待 ROLE 02 接入用户设置与前端；未部署生产。

- [现有系统基线调查](BASELINE.md)
- [数据契约 v1](DATA-CONTRACT-v1.md)
- [真实样本评估](EVALUATION.md)
- [ROLE 02 / ROLE 03 交接](ROLE02-HANDOFF.md)

## 快速验证

```bash
PYTHONPATH=. python -m pytest -q tests/test_my_radar_personalization.py
PYTHONPATH=. python tools/my_radar_evaluate.py <daily-7d.json>
```

