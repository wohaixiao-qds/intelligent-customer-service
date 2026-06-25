# 电商智能客服 RAG 开发任务清单

## 1. 文档信息

- 文档名称：电商智能客服 RAG 开发任务清单
- 版本：v1.0
- 状态：执行稿
- 更新时间：2026-06-25
- 适用范围：当前仓库 `intelligent-customer-service`
- 关联文档：
  - `docs/ecommerce-agent-enterprise-rag-demo-simplified.md`
  - `docs/ecommerce-agent-enterprise-rag-design.md`
  - `docs/ecommerce-agent-enterprise-runtime-review.md`

## 2. 文档目的

本文档用于把 `RAG 收缩版设计` 反推成一份可执行任务清单，并且明确：

1. 当前项目哪些 RAG 能力已经具备
2. 哪些能力还需要补齐，才能更像“可用的企业级 RAG”
3. 下一步开发应该先做什么，避免重复建设

这份清单只关注：

- 知识治理
- 检索链路
- 引用回答
- Trace / Retrieval 观测
- 评测与回归

这份清单不覆盖：

- 工单体系扩展
- 复杂 Runtime 演进
- 真实业务系统深接
- 大盘、控制台、权限中心

## 3. 状态说明

- `done`：当前仓库已具备，可直接使用
- `doing`：已有基础实现，但与目标版仍有差距
- `todo`：当前仓库尚未落地

## 4. 当前 RAG 基线

当前项目已经具备的 RAG 基础能力：

1. 已有 `knowledge_document / knowledge_version / knowledge_chunk` 三张核心知识表
2. 已有知识新增、编辑、发布、停用接口
3. 已有发布时切块、关键词提取、embedding 入库
4. 已有 `tenant + published + effective_time + category` 的前置过滤
5. 已有关键词召回、向量召回、混合召回
6. 已有聊天回答里的 `answer + citations + trace_summary + action`
7. 已有 `retrieval_log / retrieval_log_chunk`、响应日志与 Trace 查询接口
8. 已有知识页、聊天页、Trace 页演示界面

当前还存在的主要缺口：

1. `match_reason / has_conflict / PostgreSQL FTS` 等增强项仍未完成

## 5. 总任务视图

| 编号 | 模块 | 任务 | 优先级 | 状态 | 说明 |
| --- | --- | --- | --- | --- | --- |
| RG001 | 知识治理 | 落地文档/版本/分片三层模型 | P0 | done | 已有核心模型 |
| RG002 | 知识治理 | 实现知识新增、编辑、发布、停用接口 | P0 | done | 已有知识页和接口 |
| RG003 | 知识治理 | 发布时执行切块、关键词提取、向量入库 | P0 | done | 已有发布链路 |
| RG004 | 检索 | 实现 metadata pre-filter | P0 | done | 已含 tenant/status/time/category |
| RG005 | 检索 | 实现关键词召回 | P0 | done | 当前为应用层规则匹配 |
| RG006 | 检索 | 实现向量召回 | P0 | done | 当前为 pgvector 召回 |
| RG007 | 检索 | 实现 hybrid recall | P0 | done | 当前已支持 keyword/vector/hybrid |
| RG008 | 检索 | 对外提供 retrieval 查询接口 | P0 | done | 已有 `/api/retrieval/query` |
| RG009 | 回答 | 输出 grounded answer + citation + action | P0 | done | 已接入聊天主链路 |
| RG010 | 观测 | 落库 retrieval log、response log、trace | P0 | done | 已补齐检索过滤、召回摘要、重排摘要与最终动作日志 |
| RG011 | 前端 | 提供知识页、聊天页、Trace 页演示 | P0 | done | 当前演示面已具备 |
| RG012 | 检索 | 增加显式 rewrite contract 对齐 | P0 | done | Agent runtime 与 retrieval API 已统一 normalized_query / intent / category_hint |
| RG013 | 检索 | 升级 rerank，纳入 priority/effective_time | P0 | done | 已接入业务权重重排并输出可解释分数拆解 |
| RG014 | 回答 | 统一置信度三级分级与兜底阈值 | P0 | done | 已形成高/中/低三级分级并固化低置信度澄清兜底 |
| RG015 | 观测 | 补齐 retrieval 全链路 trace_summary 与日志字段 | P0 | done | 已补命中数、置信等级、filter/recall/rerank 摘要与最终动作展示 |
| RG016 | 评测 | 建立 `eval/golden_cases.json` | P0 | done | 已建立黄金用例文件，并在 RG023 扩充到 28 条 |
| RG017 | 评测 | 编写 `eval/run_eval.py` | P0 | done | 已输出 Recall@3、Citation Accuracy、Low Confidence Case Count |
| RG018 | 测试 | 补齐检索链路自动化测试 | P0 | done | 已覆盖过滤、混合重排、低置信兜底与 demo 资产校验 |
| RG019 | 检索 | 为引用补充 `match_reason` | P1 | done | 已打通到 retrieval hit、chat citation 与聊天页展示 |
| RG020 | 检索 | 增加相近结果冲突标记 `has_conflict` | P1 | done | Top 候选接近时自动标记冲突并下调检索置信度 |
| RG021 | 检索 | 在 PostgreSQL 内升级到 FTS 词面检索 | P1 | done | PostgreSQL 下已启用 FTS + 规则打分，非 PG 保持 fallback |
| RG022 | 观测 | Trace 页面展示更完整检索摘要 | P1 | done | 已展示 recall/rerank/conflict、召回模式与 Top 分差摘要 |
| RG023 | 评测 | 扩充黄金用例到 20-30 条 | P1 | done | 已扩充到 28 条，覆盖退款/优惠券/保修/售后/敏感 |

## 6. P0 任务拆解

### 6.1 已完成能力

| 编号 | 任务 | 当前状态 | 交付结果 |
| --- | --- | --- | --- |
| RG001 | 文档、版本、分片三层模型 | done | 知识结构可支撑版本发布与检索 |
| RG002 | 知识 CRUD + 发布/停用 | done | 知识治理主链路可操作 |
| RG003 | 发布时切块与向量入库 | done | 发布后可直接进入检索集合 |
| RG004 | metadata pre-filter | done | 企业级“先过滤、再检索”已具备基础 |
| RG005 | 关键词召回 | done | 当前 demo 级规则召回可用 |
| RG006 | 向量召回 | done | 当前 pgvector 召回可用 |
| RG007 | hybrid recall | done | 检索主链路已跑通 |
| RG008 | retrieval 查询接口 | done | 可单独调试召回效果 |
| RG009 | grounded answer + citation + action | done | 聊天回答已不是裸文本 |
| RG011 | 知识页 / 聊天页 / Trace 页 | done | 已具备演示基础面 |

### 6.2 必须补齐能力

| 编号 | 任务 | 状态 | 交付结果 | 主要改动位置 |
| --- | --- | --- | --- | --- |
| RG010 | 补齐 retrieval/response/trace 全链路日志 | done | 已可落原始 query、rewrite、filter、召回结果、重排摘要、最终动作 | `server/app/services/chat_service.py`、`server/app/models/chat.py`、`server/app/services/retrieval_service.py` |
| RG012 | 对齐显式 rewrite contract | done | 检索链路已统一输出 `normalized_query / intent / category_hint` | `server/app/services/query_rewrite.py`、`server/app/services/agents/context_builder.py`、`router.py`、`server/app/api/routes/retrieval.py` |
| RG013 | 升级 rerank 规则 | done | 已在当前单库架构下引入 `priority`、`effective_time` 加权 | `server/app/services/retrieval_service.py`、`server/tests/test_retrieval_service.py` |
| RG014 | 统一置信度三级分级 | done | 已形成 `高 / 中 / 低` 分级和统一阈值 | `server/app/services/confidence.py`、`server/app/services/agents/evidence.py`、`guardrail.py`、`response.py` |
| RG015 | 丰富 trace_summary 和 trace 详情 | done | 回答层和 Trace 页已展示命中数、动作、风险、检索摘要与命中解释 | `server/app/schemas/chat.py`、`server/app/services/agents/runtime.py`、`server/app/schemas/trace.py`、`web/src/app/chat/`、`web/src/app/trace/` |
| RG016 | 建立黄金用例文件 | done | 已新增 `eval/golden_cases.json`，并作为评测主数据源持续扩展 | `eval/` |
| RG017 | 编写评测脚本 | done | 已输出 `Recall@3`、`Citation Accuracy`、`Low Confidence Case Count` | `eval/run_eval.py` |
| RG018 | 补齐检索自动化测试 | done | 已覆盖过滤、召回、重排、低置信兜底 | `server/tests/` |

## 7. P1 增强任务

| 编号 | 任务 | 状态 | 交付结果 | 说明 |
| --- | --- | --- | --- | --- |
| RG019 | 增加 `match_reason` | done | 每条引用已可解释命中原因 | 例如“关键词命中：退款、优惠券” |
| RG020 | 增加 `has_conflict` | done | 分数接近时自动降置信度 | 适合规则冲突场景 |
| RG021 | 升级 PostgreSQL FTS | done | 词面检索更稳定 | 不引入 ES，保持单库 |
| RG022 | 增强 Trace 页面检索面板 | done | 已展示 filter、rerank、conflict | 强化企业演示效果 |
| RG023 | 扩充黄金用例到 20-30 条 | done | 已扩充到 28 条最小评测集 | 覆盖核心客服知识域 |

## 8. 推荐实施顺序

建议按下面顺序推进，避免返工：

1. `RG010` 补齐 retrieval log 与 trace 字段
2. `RG012` 对齐 rewrite contract
3. `RG013` 升级 rerank
4. `RG014` 统一置信度三级分级
5. `RG015` 丰富 trace_summary 与 Trace 页展示
6. `RG016` 建立黄金用例文件
7. `RG017` 编写评测脚本
8. `RG018` 补齐 retrieval 自动化测试

原因：

1. 先把观测补齐，后面的优化才可验证
2. 先稳定 rewrite/rerank/confidence，评测才有意义
3. 评测脚本和测试应建立在稳定链路上，而不是反过来

## 9. 第一轮冲刺建议

如果只安排一轮 RAG 冲刺，建议目标是完成这 5 个任务：

1. `RG010` 补齐 retrieval/trace 全链路日志
2. `RG013` 升级 rerank
3. `RG014` 统一低置信度分级
4. `RG016` 建立 `golden_cases.json`
5. `RG017` 编写 `run_eval.py`

这一轮结束后，系统应达到：

1. 检索为什么命中、为什么这样排序，可以说清楚
2. 低置信度场景不会硬答
3. 可以用固定案例批量验证 RAG 效果
4. 演示时既有真实链路，也有企业级观测和评测支撑

## 10. 结论

当前项目的 RAG 不是从零开始，而是已经具备了 `知识治理 + 混合检索 + 引用回答 + Trace` 的基础骨架。

下一步最有价值的事情不是继续堆页面或扩需求，而是把以下四件事补齐：

1. `完整检索观测`
2. `可解释重排`
3. `统一低置信兜底`
4. `最小评测闭环`

这样既能保持企业感，也能确保这套 RAG 真正进入“可验证、可演示、可迭代”的状态。
