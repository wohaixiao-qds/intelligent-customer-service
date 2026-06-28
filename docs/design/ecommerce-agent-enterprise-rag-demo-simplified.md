# 电商智能客服 Enterprise RAG Demo 收缩版设计

## 1. 文档目的

这份文档不是替代完整版 RAG 方案，而是给当前项目做 `企业级 demo 收缩版`。

目标是回答两个问题：

1. 为了保留“企业级 RAG”的感觉，哪些能力必须保留？
2. 为了避免 scope 膨胀，哪些能力可以暂时不做或明显简化？

> 完整版 RAG 设计的目标态愿景已合并到本文档 §13「未来演进路线」。

## 1.1 文档定位说明

这份文档的定位需要明确收紧为：

`当前项目中 Agent Runtime 之下的 RAG 子域设计文档`

它适用于回答以下问题：

1. 当前项目里的知识库应该如何收缩成企业级 demo 可落地版本
2. 当前项目里的检索链路应该保留哪些企业级特征
3. 当前项目里的引用、Trace、评测能力应该做到什么程度

它不用于替代以下文档职责：

1. `Agent Runtime 总体设计`
2. `Context / State / Decision / Tool / Guardrail / Harness` 的整体设计
3. 整个客服 Agent 系统的运行时改造蓝图

与其他文档的关系：

- [ecommerce-agent-architecture.md](ecommerce-agent-architecture.md)
  - 负责定义整个 Agent Runtime 与各子域的整体架构
- 本文档
  - 负责定义 `RAG 这一层` 应保留什么、简化什么、延后什么

因此，后续如果讨论：

- `为什么这轮要先调工具而不是先检索`
- `为什么需要 decision gate`
- `为什么要补 harness`

应优先回到 `runtime review` 文档。

如果讨论：

- `RAG 需要保留哪些企业级特征`
- `RAG 当前第一轮应该补哪些能力`
- `RAG 的范围应该收缩到哪里`

则以本文档和 `rag task list` 为准。

## 2. 收缩原则

这版 demo 只保留三类最能体现企业级价值的内容：

1. `知识可治理`
2. `检索可解释`
3. `结果可观测`

这版 demo 暂时不追求：

1. 超完整的知识生命周期平台
2. 超复杂的多策略检索实验平台
3. 完整的线上运营评测系统

一句话总结：

`保留企业级方法论，砍掉企业级运营复杂度`

## 3. 哪些必须保留

下面这些是 demo 里仍然必须保留的，不然就会退化成普通 RAG 样例。

### 3.1 必须保留：知识版本

最少保留：

- `document`
- `version`
- `published only`
- `单文档仅一个 is_active 发布版本`

原因：

- 没有版本，就没有企业级知识治理感
- 没有发布态，就无法体现“生产索引和草稿隔离”

### 3.2 必须保留：混合检索

最少保留：

- 关键词召回
- 向量召回
- 融合排序

原因：

- 只做向量检索太像普通 demo
- 混合检索更符合规则型客服场景

### 3.3 必须保留：元数据过滤

最少保留：

- `tenant_id`
- `status = published`
- `effective_time`
- `category`

原因：

- 企业级最重要的是“先过滤，再检索”
- 这是和普通聊天机器人最大的差别之一

### 3.4 必须保留：引用返回

最少保留：

- `title`
- `chunk_id`
- `score`
- `source_type`

原因：

- 没有 citation，就没有可解释性
- 没有引用，trace 价值会下降很多

### 3.5 必须保留：检索日志

最少保留：

- 原始 query
- 改写后 query
- 检索过滤条件
- 召回结果
- 重排结果
- final hits
- confidence

原因：

- 没有 retrieval log，就很难展示企业级可观测性

## 4. 哪些可以明显简化

这些是完整版里合理，但 demo 阶段可以明显收缩的部分。

### 4.1 知识状态流可以简化

完整版建议：

`draft -> reviewing -> approved -> published -> expired -> disabled`

demo 建议简化成：

`draft -> published -> disabled`

理由：

- `reviewing` 和 `approved` 是运营流程价值，不是 RAG 核心价值
- 对 demo 来说，保留“草稿与上线隔离”就够了
- `expired` 不再作为状态存在，而是在检索前根据 `effective_from / effective_to` 实时过滤
- 发布动作简化为一键发布：草稿直接切换到 `published` 并同步更新索引

### 4.2 Query Rewrite 可以简化

完整版建议做显式 rewrite 层。

demo 建议：

- 只做轻量 rewrite，基于规则 + 关键词匹配
- 只输出 3 个字段：
  - `normalized_query`
  - `intent`
  - `category_hint`
- `intent` 仅做粗分类：
  - `退款`
  - `优惠券`
  - `保修`
  - `售后`
  - `其他`

暂时不做：

- 大模型改写
- 多轮 query expansion
- 同义词图谱
- 复杂规则模板

### 4.3 Rerank 可以简化

完整版建议单独 rerank 层。

demo 建议：

- 先不用独立大模型 reranker
- 在当前项目框架下，先采用规则化加权融合
- 分数统一归一化到 `0-1`
- 当前工程可先落地为 `keyword score + vector score` 的混合归一化融合
- `priority` 和 `freshness` 保留为下一步增强项，而不是当前代码的强制要求

企业级感保留方式：

- 保留独立的 rerank 层概念
- 保留可解释的融合权重思路
- 后续可以平滑扩展为：

```text
final_score = lexical_score + semantic_score + priority_boost + freshness_boost
```

暂时不做：

- Cross-encoder reranker
- 在线 A/B 重排实验
- 多模型重排对比

### 4.4 Chunk 策略可以简化

完整版建议：

- 结构切块
- 条款切块
- 语义补切
- overlap

demo 建议：

- 保留“结构优先切块”
- 超长内容再按长度补切

暂时不做：

- 特别复杂的 chunk 类型体系
- 自适应 chunk policy
- 多 chunk 策略离线对比

### 4.5 评测体系可以简化

完整版建议：

- Recall@K
- MRR
- NDCG
- Citation Accuracy
- Refusal Precision

demo 建议先保留：

1. `Recall@3`
2. `Citation Accuracy`
3. `Low Confidence Case Count`

暂时不做：

- NDCG
- Refusal Precision 精细化统计
- 自动化大规模离线评测平台

### 4.6 多租户隔离可以简化

完整版强调多租户。

demo 建议：

- 数据结构保留 `tenant_id`
- 逻辑上支持 tenant filter
- 只准备 1 个 demo tenant

暂时不做：

- 多租户控制台
- 租户级索引物理隔离
- 不同 tenant 的评测对比看板

### 4.7 冲突知识处理可以简化

完整版建议专门做冲突检测策略。

demo 建议：

- 先保留“发布时间 / priority / active version”优先级
- 若命中多个结果分数接近，则降低 confidence

暂时不做：

- 专门的冲突检测引擎
- 冲突知识专题面板

补充建议：

- 如果最高分结果与次高分结果差值 `< 0.05`，可以标记 `has_conflict = true`
- 这是 P1 加分项，不单独扩展成治理模块

## 5. 哪些现在可以不做

以下内容虽然属于企业级长期方向，但这版 demo 可以直接不做。

### 5.1 不做完整知识审核流

先不做：

- 审核人
- 审批记录
- 审批意见流

### 5.2 不做知识灰度发布

先不做：

- 新旧索引灰度对比
- 部分渠道灰度
- 部分客服组灰度

### 5.3 不做复杂运营看板

先不做：

- 知识命中排行榜
- 运营异常分析平台
- 大盘式质量看板

### 5.4 不做高级索引管理

先不做：

- 多索引版本切换
- 召回策略实验平台
- 索引构建任务编排系统

### 5.5 不做完整平台化扩张

先不做：

- 复杂管理后台
- 运营大盘
- 租户控制台
- 细粒度权限体系

## 6. Demo 版保留架构

收缩后建议只保留四层：

1. 知识治理层
2. 检索层
3. Agent 证据消费层
4. Trace / Log 观测层

```mermaid
flowchart LR
    A["知识文档"] --> B["版本与发布"]
    B --> C["切块 + embedding + keyword"]
    C --> D["Metadata Filter
    tenant/status/effective_time/category"]
    D --> E["Hybrid Recall
    keyword + vector"]
    E --> F["Simple Rerank
    lexical + semantic"]
    F --> G["Top Evidence + Citations"]
    G --> H["Agent Answer / Clarify"]
    F --> I["Retrieval Log / Trace"]
    G --> I
```

## 7. Demo 版最小数据模型

### 7.1 保留

这里的“最小数据模型”特指 `RAG 核心链路最小表集`，不是整个项目的全量表结构。

当前项目作为企业级智能客服工程，仍然会保留会话、消息、响应日志、Trace 节点、工具调用、工单等外围支撑表；这里收缩的是知识库与检索主链路，不是否定整个工程框架。

必须保留的表：

1. `knowledge_document`
2. `knowledge_version`
3. `knowledge_chunk`
4. `retrieval_log`
5. `retrieval_log_chunk`

字段收缩约束：

- `knowledge_document`：保留 `tenant_id`、`title`、`category`、`status`、`priority`、`effective_from`、`effective_to`、`source`、`owner`
- `knowledge_version`：保留 `document_id`、`version_no`、`content`、`is_active`、`published_at`
- `knowledge_chunk`：保留 `document_id`、`version_id`、`chunk_index`、`content`、`keywords`、`token_count`、`embedding`、`metadata`
- `retrieval_log`：保留 query、rewrite、filter、confidence、latency、final_action 等全链路关键字段
- `retrieval_log_chunk`：保留每次命中的 chunk、分路来源、原始分与最终分

与当前项目框架的关系：

- 当前工程除以上 5 张 RAG 核心表外，还存在 `session`、`message`、`response_log`、`response_citation`、`trace_node_log`、`tool_call_log`、`conversation_state` 等会话与观测支撑表
- 这些表不属于本节要收缩掉的对象，而是企业级 Agent 外围能力的一部分
- 因此这份文档的收缩目标应理解为：`收缩 RAG 范围，不拆掉现有客服 Agent 框架`

### 7.2 不建

这版 demo 直接不建：

1. `evaluation_case`
2. `knowledge_review_record`
3. `knowledge_publish_job`

补充说明：

- `evaluation_case` 不建表，但 `eval/golden_cases.json` 和 `eval/run_eval.py` 仍然属于 P0 必做交付物

## 8. Demo 版最小检索链路

推荐最小链路：

1. 用户问题输入
2. 轻量 query rewrite
3. metadata pre-filter
4. keyword recall
5. vector recall
6. 分数融合 rerank
7. evidence selection
8. 引用返回
9. confidence 分级
10. answer / clarify 输出

实现约束：

- 必须严格遵循 `先过滤，再检索`
- filter 最少包括：
  - `tenant_id`
  - `status = published`
  - 当前时间命中 `effective_from / effective_to`
  - `category`
- 召回路径只保留两条：
  - 关键词召回
  - 向量召回
- 不再增加高优知识召回、分类专用召回等额外分路
- 当前项目聊天主链路建议保留 `1 主证据 + 最多 1 条辅助证据`
- 更完整的命中结果、分数和来源类型继续通过 retrieval 接口或 trace 明细暴露

当前项目框架下建议区分两类输出：

1. `retrieval` 检索接口：
   - 返回 `mode + hits`
   - 用于知识召回调试、检索效果验证、企业级可观测
2. `chat/agent` 回答接口：
   - 返回 `answer + citations + trace_summary + action`
   - 用于真实客服应答

面向最终回答的建议返回结构：

```json
{
  "answer": "根据《优惠券使用规则》，退款按实际支付金额返还。",
  "action": "reply",
  "citations": [
    {
      "document_id": "doc_xxx",
      "title": "优惠券使用规则",
      "chunk_id": "xxx",
      "category": "coupon"
    }
  ],
  "trace_summary": {
    "intent": "退款",
    "retrieval_confidence": 0.91,
    "risk_level": "low"
  }
}
```

补充说明：

- `score`、`source_type`、完整 hit 列表更适合放在 retrieval 结果或 trace 详情中
- 聊天回答面向用户展示时，保留精简 citation 更符合当前项目接口形态
- 这并不会削弱企业感，因为企业级可解释性仍然由 retrieval log 和 trace 页面承载

低置信度兜底要求：

- 置信度分为 `高 / 中 / 低` 三档
- `低置信度` 不能强行回答，必须走澄清或兜底话术
- 这项从 P1 提升为 P0，因为它直接决定 demo 是否像“企业级系统”而不是“普通问答”
- 当前项目中，`action` 建议统一使用 `reply / clarify / handoff`

## 9. Demo 版最小评测设计

建议先准备 20 到 30 条 golden set，用于展示“这不是拍脑袋回答”。

推荐题型分布：

1. 退款 5 条
2. 优惠券 5 条
3. 保修 5 条
4. 售后流程 5 条
5. 敏感问题 3 到 5 条

先只评三件事：

1. 正确知识是否进入 top3
2. 回答引用是否正确
3. 哪些问题低置信度

P0 交付要求：

- 提供 `eval/golden_cases.json`
- 提供 `eval/run_eval.py`
- 脚本输出至少包含：
  - `Recall@3`
  - `Citation Accuracy`
  - `Low Confidence Case Count`

## 10. 推荐的 Demo 版 MVP 范围

如果你要做一个“看起来企业级，但不会失控”的 RAG demo，我建议只做这 8 项：

1. 知识文档 + 版本发布
2. 生效时间过滤 + 发布态过滤
3. 结构化切块
4. hybrid recall
5. 规则化 rerank
6. citation 返回
7. 低置信澄清兜底
8. retrieval trace + eval 脚本

技术栈约束：

1. 沿用现有项目技术栈，不因 demo 收缩而更换基础设施
2. 后端继续使用 `FastAPI + SQLAlchemy + Alembic`
3. 数据存储与向量检索继续使用 `PostgreSQL + pgvector`
4. 关键词检索继续保持在 `PostgreSQL` 单库架构内
5. 前端演示继续复用现有 `web` 工程，不额外切到 `Gradio`
6. demo 的收缩重点是能力范围收缩，不是技术栈替换

补充说明：

- 当前工程里的关键词召回可以先采用应用层词项匹配与规则打分
- 后续若需要更强的词面检索能力，再平滑升级到 `PostgreSQL Full-Text Search`
- 这样既不破坏当前实现，又保留企业级演进路径

## 11. 对完整版文档的删减建议

如果你要把完整版文档改成 demo 版，可以按下面收缩：

### 保留原样

- 目标定义
- 数据模型主实体
- 混合检索主链路
- 引用返回
- 检索日志

### 缩写即可

- Query Rewrite
- Rerank
- Chunk 类型
- 多租户
- 评测指标
- 技术选型只保留当前项目已落地版本

### 可以删掉

- 完整知识审核状态流
- 灰度发布
- 复杂看板
- 冲突知识专题机制
- 高级索引运维设计

## 12. 最终结论

这版 enterprise demo 最合理的定位不是：

`我做了一个完整企业 RAG 平台`

而是：

`我做了一个具备企业级方法论的 RAG 样板工程`

对当前项目来说，最合理的收缩结果是：

1. 保留 `版本发布`
2. 保留 `混合检索`
3. 保留 `metadata filter`
4. 保留 `citation`
5. 保留 `retrieval trace`
6. 保留 `低置信度兜底`
7. 保留 `最小评测脚本`
8. 延后大部分运营化、平台化能力

如果后续继续往实现推进，最值得先做的 3 个点是：

1. `轻量 Query Rewrite`
2. `规则化 Rerank`
3. `Match Reason / Retrieval Explanation`

## 13. 未来演进路线（来自完整版 RAG 设计）

本节合并自原《Enterprise RAG 设计方案》的目标态愿景，作为 demo 收缩版之上的长期路线图；demo 版按需逐步引入，不一次性铺开。

企业级 RAG 的重点不在「功能多」，而在四点：**知识可治理、检索可解释、结果可评测、风险可兜底**。

### 13.1 当前 demo 已具备

文档/版本/chunk 基础模型、本地 embedding、混合检索雏形、trace 与 retrieval log、多租户底座、低置信度兜底、最小评测脚本。

### 13.2 尚未补齐的关键能力（按优先级）

| 优先级 | 能力 | 说明 |
|---|---|---|
| P0 | 知识审核状态流 | `draft / reviewing / approved / published / expired` 全状态机 |
| P0 | Query Rewrite 显式层 | 独立节点 + 日志，替代当前规则级改写 |
| P0 | 检索重排（Rerank）层 | hybrid recall 之后显式 rerank，替代当前规则加权 |
| P0 | `match_reason` 命中原因 | 解释为什么命中，前端的引用理由 |
| P0 | 离线评测用例表 + 脚本 | `evaluation_case` 表与指标输出（当前用 `eval/golden_cases.json` 文件式替代） |
| P1 | 知识冲突检测 | 多候选取舍时的冲突识别与降置信 |
| P1 | 文档时效失效任务 | 过期知识自动下线策略 |
| P1 | 命中统计看板 / 低置信案例池 | 运营观测 |
| P2 | 租户级知识效果对比、灰度发布索引、多策略 A/B 检索评测 | 平台化能力 |

### 13.3 建议推进顺序

Query Rewrite → Rerank → Match Reason → Evaluation Set → Knowledge State Flow。

> 每层的目标态设计（治理 / 数据 / 索引 / 检索决策 / 安全 / 评测六层）详见 git 历史中的完整版《Enterprise RAG 设计方案》。
