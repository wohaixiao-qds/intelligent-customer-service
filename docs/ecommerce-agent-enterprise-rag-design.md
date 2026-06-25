# 电商智能客服 Enterprise RAG 设计方案

## 1. 文档信息

- 文档名称：Enterprise RAG 设计方案
- 适用范围：电商智能客服项目
- 聚焦范围：仅覆盖 `RAG / 知识治理 / 检索 / 评测 / 可观测性`
- 不覆盖内容：工单流转、订单履约、物流查询、CRM 集成

## 2. 目标定义

本方案的目标不是实现一个“能查到知识”的 Demo 检索模块，而是构建一套具备企业级可控性、可解释性和可评测性的 RAG 基础设施，服务于电商客服智能体。

企业级 RAG 的核心目标：

1. 可治理：知识从草稿到上线全程可追踪、可审核、可回滚。
2. 可解释：每次回答都能说明命中了哪些知识、为什么命中。
3. 可隔离：支持多租户、渠道、场景、时效和权限隔离。
4. 可评测：能持续衡量召回、排序、引用准确率和拒答质量。
5. 可兜底：低置信度、冲突知识、过期知识时能稳定降级。

## 3. 设计边界

本设计聚焦如下主链路：

`知识接入 -> 清洗切块 -> 索引构建 -> 查询改写 -> 召回 -> 重排 -> 证据选择 -> 引用返回 -> 评测观测`

系统不追求覆盖完整客服平台，而是优先把以下两件事做深：

1. 让知识真正可管理。
2. 让检索结果真正可解释、可评估、可上线。

## 4. 企业级 RAG 总体架构

建议将 RAG 拆为六层：

1. 知识治理层
2. 数据处理层
3. 索引层
4. 检索决策层
5. 安全控制层
6. 评测观测层

```mermaid
flowchart LR
    A["知识来源
    商品 / 政策 / 活动 / SOP"] --> B["知识治理层
    draft/review/publish/expire"]
    B --> C["数据处理层
    解析/清洗/切块/标签/embedding"]
    C --> D["索引层
    BM25 / Full-text / Vector"]
    E["用户问题"] --> F["检索决策层
    rewrite / recall / rerank / fusion"]
    D --> F
    F --> G["证据选择
    top chunks / citations / confidence"]
    G --> H["Agent 响应层"]
    F --> I["评测观测层
    retrieval log / offline eval / quality dashboard"]
    B --> I
    G --> I
```

## 5. 分层设计

### 5.1 知识治理层

职责：

- 管理知识文档与版本
- 控制文档生命周期
- 决定哪些版本可以进入生产索引
- 管理责任人、来源、发布时间和适用范围

推荐状态机：

`draft -> reviewing -> approved -> published -> expired -> disabled`

关键原则：

1. 只有 `published` 版本可以进入生产检索。
2. 草稿和审核中内容不参与线上召回。
3. 文档必须带责任人、来源、发布时间和变更说明。
4. 过期知识必须自动失效，不依赖人工记忆。

### 5.2 数据处理层

职责：

- 接收原始知识
- 提取结构
- 做清洗和标准化
- 按业务规则切块
- 生成检索索引所需特征

主要处理步骤：

1. 文档解析
2. 内容清洗
3. 结构识别
4. Chunk 生成
5. 标签抽取
6. 关键词抽取
7. Embedding 生成
8. 索引写入

### 5.3 索引层

企业级客服 RAG 不建议只做向量检索。

建议最小组合：

1. 关键词索引
2. 向量索引
3. 元数据过滤索引

推荐策略：

- `BM25 / full-text` 处理规则词、SKU、活动名、退款词汇
- `vector` 处理语义近义表达
- `metadata filter` 处理租户、状态、时效、渠道和范围

### 5.4 检索决策层

建议拆成四步：

1. Query Rewrite
2. Recall
3. Rerank
4. Evidence Selection

#### Query Rewrite

职责：

- 标准化用户问题
- 提取核心意图
- 补足领域关键词
- 构造更适合检索的 query

示例：

- 原问题：`耳机进水给不给修`
- 改写后：`蓝牙耳机 进水 保修范围 售后规则`

#### Recall

建议并行召回：

1. 关键词召回
2. 向量召回
3. 高优先级知识召回
4. 类别过滤召回

#### Rerank

重排分数建议综合以下因素：

- 语义相似度
- 关键词覆盖率
- 文档优先级
- 发布时间
- 是否当前生效
- 是否属于目标渠道或场景

建议公式思路：

`final_score = semantic_score + lexical_score + priority_boost + freshness_boost + policy_boost`

#### Evidence Selection

目标不是把所有命中文档塞给 Agent，而是选择少量高质量证据：

- 1 条主命中
- 1 到 2 条辅助命中
- 返回 citation、chunk_id、title、score、match_reason

### 5.5 安全控制层

企业级 RAG 的关键不是“搜得多”，而是“先过滤正确，再搜”。

线上检索前必须过滤：

1. `tenant_id`
2. `status = published`
3. `effective_from <= now <= effective_to`
4. `channel_scope`
5. `audience_scope`
6. `category_scope`
7. `disabled = false`

### 5.6 评测观测层

目标：

- 判断知识是否真的被召回
- 判断排序是否合理
- 判断答案引用是否可信
- 判断何时应该拒答或澄清

至少沉淀四类指标：

1. Recall@K
2. MRR / NDCG
3. Citation Accuracy
4. Refusal Precision

## 6. 数据模型设计

### 6.1 `knowledge_document`

文档主实体，用于承载知识治理。

建议字段：

- `id`
- `tenant_id`
- `category`
- `title`
- `source`
- `owner`
- `status`
- `priority`
- `effective_from`
- `effective_to`
- `channel_scope`
- `audience_scope`
- `extra_metadata`
- `created_at`
- `updated_at`

### 6.2 `knowledge_version`

文档版本实体，用于保证可回滚、可发布。

建议字段：

- `id`
- `document_id`
- `version`
- `content`
- `change_summary`
- `review_result`
- `is_active`
- `published_at`
- `created_at`
- `updated_at`

### 6.3 `knowledge_chunk`

检索的最小工作单元。

建议字段：

- `id`
- `document_id`
- `version_id`
- `chunk_index`
- `content`
- `summary`
- `keywords`
- `token_count`
- `embedding`
- `extra_metadata`
- `created_at`

### 6.4 `retrieval_log`

检索链路观测核心表。

建议字段：

- `id`
- `tenant_id`
- `session_id`
- `query`
- `normalized_query`
- `intent`
- `filters`
- `retrieval_mode`
- `retrieval_confidence`
- `retrieval_reason`
- `created_at`

### 6.5 `retrieval_log_chunk`

记录某次召回中每个 chunk 的排名和得分。

建议字段：

- `retrieval_log_id`
- `chunk_id`
- `rank`
- `score`
- `source_type`

### 6.6 `evaluation_case`

离线评测集。

建议字段：

- `id`
- `tenant_id`
- `question`
- `expected_doc_ids`
- `expected_answer_points`
- `scenario`
- `risk_level`
- `status`

## 7. 知识接入设计

### 7.1 知识来源

电商客服场景常见来源：

1. 商品知识
2. 售后规则
3. 活动政策
4. SOP
5. FAQ
6. 公告
7. 法务审定条款

### 7.2 接入流程

推荐流程：

1. 导入原始知识
2. 解析结构
3. 自动分类与打标签
4. 人工审核
5. 生成版本
6. 发布入索引

### 7.3 接入原则

1. 接入和发布分离
2. 原文保留，可审计
3. 每次发布都产生版本
4. 所有线上知识都能追溯到来源

## 8. Chunk 策略设计

### 8.1 不推荐的做法

不建议只按固定 token 长度硬切。

原因：

- 电商规则天然有条款边界
- 纯长度切分容易打断退款条件或保修范围
- 后续引用解释性差

### 8.2 推荐切块策略

优先级如下：

1. 按结构切块
2. 按条款切块
3. 超长内容再做语义补切
4. 保留少量 overlap

### 8.3 建议 chunk 类型

适合电商客服的 chunk 类型：

1. 规则条款块
2. 活动限制块
3. 商品参数块
4. 售后步骤块
5. FAQ 问答块

### 8.4 Chunk 元数据建议

每个 chunk 至少保留：

- `tenant_id`
- `category`
- `document_id`
- `version_id`
- `source`
- `priority`
- `effective_time`
- `risk_level`
- `channel_scope`

## 9. 检索策略设计

### 9.1 检索总体流程

```mermaid
sequenceDiagram
    participant U as User Query
    participant Q as Query Rewrite
    participant R as Recall Layer
    participant K as Keyword Index
    participant V as Vector Index
    participant E as Rerank Engine
    participant S as Evidence Selector
    participant A as Agent

    U->>Q: 原始问题
    Q->>R: 标准化 query + filters
    R->>K: keyword recall
    R->>V: vector recall
    K-->>R: lexical hits
    V-->>R: semantic hits
    R->>E: merged recall set
    E-->>S: reranked hits
    S-->>A: top evidence + citations + confidence
```

### 9.2 Query Rewrite 设计

建议 rewrite 输出：

- `normalized_query`
- `intent`
- `category_hint`
- `query_terms`
- `filters`

### 9.3 Recall 设计

推荐 recall 输出：

- 关键词召回集合
- 向量召回集合
- 合并候选集合
- 每条召回来源

### 9.4 Rerank 设计

若后期需要升级，可引入独立 reranker。

MVP 阶段至少支持：

1. 词面相关性
2. 向量相关性
3. 文档优先级加权
4. 生效时间加权
5. 规则类文档加权

## 10. 冲突知识与低置信度设计

### 10.1 冲突知识

企业场景中常见冲突：

- 不同版本规则不一致
- SOP 与政策条款冲突
- 活动临时例外覆盖通用规则

建议优先级：

1. 生效版本优先
2. 时效新者优先
3. 高优先级文档优先
4. 政策规则高于 SOP
5. 检测冲突后降置信度

建议打标：

- `conflict_knowledge`
- `policy_override`
- `expired_reference_attempt`

### 10.2 低置信度处理

建议三档策略：

1. 高置信度：直接答复并给引用
2. 中置信度：答复 + 要求补充信息
3. 低置信度：不输出结论，只澄清或拒答

## 11. 回答引用设计

回答层建议强制返回：

- `answer`
- `citations`
- `retrieval_confidence`
- `evidence_summary`
- `risk_flags`

引用信息建议包含：

- `document_id`
- `chunk_id`
- `title`
- `category`
- `score`
- `source_type`
- `match_reason`

## 12. 评测设计

### 12.1 离线评测集

建议按照电商场景分桶：

1. 退款
2. 退货
3. 保修
4. 优惠券
5. 发票
6. 售后流程
7. 敏感投诉

### 12.2 核心指标

建议第一阶段至少追踪：

1. `Recall@3`
2. `Recall@5`
3. `MRR`
4. `Citation Accuracy`
5. `Conflict Detection Rate`
6. `Refusal Precision`

### 12.3 线上观测

每次检索都建议记录：

- 原始 query
- rewrite query
- filters
- recall set
- rerank set
- final hits
- confidence
- latency
- 最终 action

## 13. 多租户设计

企业级 RAG 从第一天就要 tenant-aware。

原则：

1. 每个租户默认独立知识空间
2. 召回前先按 `tenant_id` 过滤
3. 评测集按租户管理
4. 允许租户保留专有政策和活动规则

初期建议：

- 逻辑隔离即可

后续若规模增长：

- 再考虑索引物理隔离

## 14. 当前项目映射

结合当前仓库现状，已有基础能力：

1. 文档、版本、chunk 基础模型
2. 本地 embedding
3. 混合检索雏形
4. trace 与 retrieval log
5. 多租户底座

当前尚未补齐的企业级 RAG 关键能力：

1. 知识审核状态流
2. Query Rewrite 显式层
3. 检索重排层
4. 命中原因解释
5. 评测数据集与指标输出
6. 冲突知识检测
7. 过期知识自动处理策略

## 15. MVP 开发清单

若下一阶段只继续深挖 `Agent + RAG`，建议优先级如下：

### P0

1. 增加知识状态流：`draft / reviewing / approved / published / expired`
2. 增加 Query Rewrite 节点与日志
3. 增加 hybrid recall 后的 rerank 层
4. 增加 `match_reason` 返回字段
5. 增加离线评测用例表和基础评测脚本

### P1

1. 增加知识冲突检测
2. 增加文档时效失效任务
3. 增加知识命中统计看板
4. 增加低置信度案例池

### P2

1. 增加租户级知识效果对比
2. 增加灰度发布索引
3. 增加多策略 A/B 检索评测

## 16. 结论

企业级 RAG 的重点不在“功能多”，而在于：

1. 知识可治理
2. 检索可解释
3. 结果可评测
4. 风险可兜底

对于当前项目，最合理的下一步不是继续横向扩展客服外围能力，而是纵向把以下两条做深：

1. `RAG 检索增强`
2. `知识治理与评测体系`

如果后续继续推进实现，建议从以下顺序开始：

1. Query Rewrite
2. Rerank
3. Match Reason
4. Evaluation Set
5. Knowledge State Flow
