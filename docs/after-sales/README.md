# 售后场景文档

本目录用于沉淀项目的售后场景覆盖方案、场景树设计、问法文法和后续补全优先级，作为售后意图识别、知识建设、工具建设和评测用例设计的统一依据。

## 文档清单

- `after-sales-coverage-plan.md`
  - 售后 12 个业务环节与当前项目能力映射
  - 首版补全范围、优先级和阶段目标
- `after-sales-scenario-taxonomy.md`
  - 售后场景树
  - 二级场景与三级节点拆分
  - 场景数量规划与样例数量建议
- `after-sales-utterance-grammar.md`
  - 售后问法文法
  - 槽位定义
  - 六个二级场景的识别模式
- `after-sales-knowledge-backlog.md`
  - 首批售后知识清单
  - `rule + process` 优先知识范围
  - 文档与场景节点映射、编写建议和验收标准
- `after-sales-eval-first-batch.md`
  - 首批售后 eval case 清单
  - 约 15 条最小落地 case
  - 覆盖 `rule / process / apply / complaint / progress`
- `after-sales-eval-first-batch.json`
  - 与现有 `golden_cases` 风格对齐的首批售后评测数据草稿
  - 已补 `expected_scenario`、`current_testability` 与页面可测标记
- `after-sales-page-test-guide.md`
  - 页面侧售后测试说明
  - 可直接输入的话术、预期动作、预期链路和 Trace 观察点
  - 当前链路中 LLM 是否参与的边界说明

## 程序化回归入口

当前售后首批评测已提供可执行回归入口，可直接运行：

```bash
cd /Users/zhangyu/CodeDevelopment/intelligent-customer-service
./.venv/bin/python -m pytest server/tests/test_after_sales_eval_harness.py -q
```

这条回归会读取：

- [after-sales-eval-first-batch.json](after-sales-eval-first-batch.json)

并将其中的首批售后 case 转换成 harness 场景，验证：

- `after_sales_rule`
- `after_sales_process`
- `after_sales_apply`
- `after_sales_progress`
- `after_sales_complaint`

## 使用建议

建议后续按以下顺序使用本目录：

1. 先阅读 `after-sales-coverage-plan.md`，统一售后业务边界和建设优先级。
2. 再阅读 `after-sales-scenario-taxonomy.md`，确定二级场景和三级节点的目标覆盖面。
3. 最后基于 `after-sales-utterance-grammar.md` 设计路由规则、LLM prompt、样例集和评测集。
4. 在进入知识建设时，使用 `after-sales-knowledge-backlog.md` 规划首批售后知识文档。
5. 在进入回归设计时，使用 `after-sales-eval-first-batch.md` 和 `after-sales-eval-first-batch.json` 作为首批售后评测草稿。
6. 在页面联调与验收阶段，使用 `after-sales-page-test-guide.md` 执行手工测试与链路核对。
