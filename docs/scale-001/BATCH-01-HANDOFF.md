# SHOWCASE AND SCALE-001 — 首批交付（目标清单与十品类模板）

## 文件
- 200款目标清单：docs/data/scale-001/target-products-200.json
- 首批20款（10现有旗舰+10新增）：docs/data/scale-001/batch-01-20.json
- 十品类参数模板：docs/data/scale-001/category-templates-v1.json

## 使用说明
- 现有旗舰标记 existing_flagship=true，不重复计数；新目标 product_id=SCALE-001-xxx。
- 未知监管标识留空，由流水线以openFDA UDI/510(k)/PMA精确型号+品牌核实，禁止跨品牌/同系列套用。
- 第一批20款立即交付工程建设Agent；其余180款按优先级P1/P2逐步核验。
- Newhost当前SSH超时，文件已置于仓库供恢复连接后拉取；工程Agent可从GitHub raw读取。
