# 第 12 轮（S-140）：`config/` 从没进过发布——三层，每层都从上面看不见

## 现象

第 11 轮让 warm 在部署后预计算技术图谱产物，接口因此能返回 200。第 12 轮一改 warm 的调度，接口又变回 503，日志说：

```
[map ] 说不了：TaxonomyError: radar configuration is missing:
       /srv/medradar/radar/releases/intel-v4-.../medradar/_config/radar/topics.json
```

## 三层原因（逐层被下一层的证据推翻）

1. **查找路径**：`load_taxonomy()` 默认找包内 `medradar/_config`，这个布局里根本不存在；正身是**发布根的 `config/radar/`**。
2. **打包**：`tools/deploy.py` 的 `TREES` 是 `("medradar","tools","docs","deploy","tests")`——**没有 `config`**，所以 tar 里从来没有它。
3. **解包**：`tools/deploy_release.sh` 有三处 `for tree in …` 循环，清单里同样没有 `config`，即使 tar 里有也不会被解出来。

三层任何一层不修，warm 的预计算都以同一个 `TaxonomyError` 失败，而理由每次不同。

## 证据链

```
改动前（服务器）: 发布里有 config/radar: 0        · 日志 TaxonomyError
打包端修正后    : tar 顶层 = deploy docs medradar tests tools   ← 仍然没有 config
解包端修正后    : 脚本三处循环已含 config，但发布仍 0（该次部署因 SHA 相同被跳过，用的是旧 tar）
```

## 教训

- **"手动能成、unit 失败"几乎总是上下文差异**，本轮差的是 `config/` 在不在发布里；
- **发布树的清单有三份**（打包端的 TREES、解包端的三个循环），改一份要同步另外两份，否则修了也没用；
- **同一个错误可以有三层，而每一层都表现为同一个异常**：只盯着异常文本会以为没修好，其实是下一层还没轮到。

## 待办（下一轮）

1. 用新 SHA 部署一次，确认 `config/radar/topics.json` 落进发布；
2. warm 应打印 `[map ] payload -> …`，接口 200；
3. 把"发布树清单三处同步"做成一个测试，防止第四层。
