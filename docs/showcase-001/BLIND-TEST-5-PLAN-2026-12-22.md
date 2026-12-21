# 五款陌生产品盲测计划与预检（2026-12-22）

## 盲测对象
1. 监护：Mindray BeneVision N17
2. 呼吸：Hamilton C6
3. 麻醉：Mindray A9
4. 母婴：Philips Avalon FM30
5. 影像：Canon Aplio i800

## 目标
- 不从既有旗舰复制档案；由Newhost流水线从UDI/510(k)/官方页/IFU独立检索并生成，再与本清单预检比对。
- 必查：精确型号/品牌边界、UDI跨品牌、原始文件参数提取数量（不得72页0参数）、中文翻译/单位换算、型号适用范围、专利归属、论文关联、页码/摘要证据。

## 当前预检结果（诚实记录）
- Newhost SSH 100.72.235.55:22 当前连接超时，无法与流水线联调；已通过共享仓库交接首批20款与模板。
- openFDA UDI 首次预检：Hamilton C6 精确记录 1 条（Hamilton Medical AG，model 160021，DI 07630002808590）；Mindray BeneVision N17/Mindray A9/Avalon FM30/Aplio i800 的初次查询未返回匹配或网络失败，需流水线以正确字段（brand_name+company_name/version_or_model_number）复核。
- 预检尚未宣称盲测完成：待Newhost恢复后必须运行实际抽取+审核，不接受手写完整档案代替自动生成。

## 质量审核门槛（新增强制）
- UDI合规：每条候选记录必须有brand/manufacturer/version_or_model_number与目标精确匹配；跨品牌或跨型号候选中比例>0即隔离，不得引用其参数。
- 参数提取：每个参数必须有原文位置（页码/章节/表格）、原始摘录、单位、适用型号/条件；PDF页数不作为研究深度依据。
- 0参数/低提取：对72页提取0参数的情况记录失败原因（扫描件/字体/权限/解析器），不得宣称完成；回退到官方HTML/技术数据并保留证据。
- 自动生成审核：抽查至少 N 个字段（identity/UDI/5参数/1专利/1论文）人工复核；错误即降级，不允许用通用模板填充。
