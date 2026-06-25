# 电商智能客服 Agent 数据库设计文档

## 1. 文档信息

- 文档名称：电商智能客服 Agent 数据库设计文档
- 版本：v1.0
- 状态：初稿
- 更新时间：2026-06-24
- 关联需求：`docs/ecommerce-agent-requirements.md`
- 关联架构：`docs/ecommerce-agent-architecture.md`

## 2. 设计目标

本数据库设计用于支撑以下核心能力：

- 会话与消息管理
- 知识文档与知识分片管理
- 知识版本、生效时间与状态控制
- 检索日志与回答日志记录
- Agent Trace 节点追踪
- 用户反馈沉淀

MVP 阶段统一采用 `PostgreSQL + pgvector`。

## 3. 设计原则

- 结构化字段优先，便于过滤、排序和追溯
- 日志与业务数据分表，避免相互污染
- 知识文档与知识分片分离，便于版本化和检索
- 预留 JSON 字段承载扩展信息，但核心字段保持显式
- 首期优先满足 Agent + 知识库主流程，不做过度抽象

## 4. 枚举定义建议

### 4.1 knowledge_category

- `product`
- `policy`
- `campaign`
- `sop`

### 4.2 knowledge_status

- `draft`
- `published`
- `disabled`

### 4.3 session_status

- `active`
- `closed`

### 4.4 message_role

- `user`
- `assistant`
- `system`

### 4.5 response_action

- `reply`
- `clarify`
- `handoff`

### 4.6 risk_level

- `low`
- `medium`
- `high`

### 4.7 trace_node_status

- `success`
- `failed`
- `skipped`

### 4.8 feedback_type

- `helpful`
- `unhelpful`
- `needs_fix`

## 5. 核心关系图

```mermaid
erDiagram
    SESSION ||--o{ MESSAGE : contains
    SESSION ||--o{ RETRIEVAL_LOG : has
    SESSION ||--o{ RESPONSE_LOG : has
    SESSION ||--o{ TRACE_NODE_LOG : has
    SESSION ||--o{ FEEDBACK : has

    KNOWLEDGE_DOCUMENT ||--o{ KNOWLEDGE_VERSION : owns
    KNOWLEDGE_VERSION ||--o{ KNOWLEDGE_CHUNK : split_into

    RETRIEVAL_LOG ||--o{ RETRIEVAL_LOG_CHUNK : ranks
    KNOWLEDGE_CHUNK ||--o{ RETRIEVAL_LOG_CHUNK : retrieved

    RESPONSE_LOG ||--o{ RESPONSE_CITATION : cites
    KNOWLEDGE_CHUNK ||--o{ RESPONSE_CITATION : referenced_by
```

## 6. 表设计

### 6.1 session

用途：

- 存储一次对话会话的基础信息

字段设计：

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | uuid | PK | 会话 ID |
| user_id | varchar(64) | nullable | 用户 ID |
| channel | varchar(32) | not null | 渠道，如 web/app/wechat |
| status | varchar(16) | not null | 会话状态 |
| summary | text | nullable | 会话摘要 |
| metadata | jsonb | not null default '{}' | 扩展信息 |
| created_at | timestamptz | not null | 创建时间 |
| updated_at | timestamptz | not null | 更新时间 |

索引建议：

- `idx_session_user_id`
- `idx_session_created_at`

### 6.2 message

用途：

- 存储会话中的消息记录

字段设计：

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | uuid | PK | 消息 ID |
| session_id | uuid | FK -> session.id | 会话 ID |
| role | varchar(16) | not null | user/assistant/system |
| content | text | not null | 消息正文 |
| message_order | int | not null | 当前会话内顺序 |
| metadata | jsonb | not null default '{}' | 附加信息 |
| created_at | timestamptz | not null | 创建时间 |

索引建议：

- `idx_message_session_id`
- `idx_message_session_order`

### 6.3 knowledge_document

用途：

- 存储知识主题级文档，不直接参与向量检索

字段设计：

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | uuid | PK | 文档 ID |
| title | varchar(255) | not null | 文档标题 |
| category | varchar(32) | not null | 知识分类 |
| tags | jsonb | not null default '[]' | 标签数组 |
| source | varchar(255) | not null | 来源 |
| source_ref | varchar(255) | nullable | 来源引用 |
| status | varchar(16) | not null | draft/published/disabled |
| priority | int | not null default 50 | 优先级，数值越高优先越高 |
| effective_from | timestamptz | nullable | 生效时间 |
| effective_to | timestamptz | nullable | 失效时间 |
| current_version_id | uuid | nullable | 当前激活版本 |
| owner | varchar(64) | nullable | 维护人 |
| metadata | jsonb | not null default '{}' | 扩展字段 |
| created_at | timestamptz | not null | 创建时间 |
| updated_at | timestamptz | not null | 更新时间 |

索引建议：

- `idx_knowledge_document_category`
- `idx_knowledge_document_status`
- `idx_knowledge_document_effective_range`

### 6.4 knowledge_version

用途：

- 存储知识文档版本

字段设计：

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | uuid | PK | 版本 ID |
| document_id | uuid | FK -> knowledge_document.id | 文档 ID |
| version | varchar(32) | not null | 版本号 |
| content | text | not null | 完整正文 |
| change_summary | text | nullable | 版本变更说明 |
| is_active | boolean | not null default false | 是否当前激活版本 |
| published_at | timestamptz | nullable | 发布时间 |
| created_at | timestamptz | not null | 创建时间 |
| updated_at | timestamptz | not null | 更新时间 |

唯一约束建议：

- `(document_id, version)`

索引建议：

- `idx_knowledge_version_document_id`
- `idx_knowledge_version_active`

### 6.5 knowledge_chunk

用途：

- 存储参与检索的知识片段

字段设计：

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | uuid | PK | 分片 ID |
| document_id | uuid | FK -> knowledge_document.id | 文档 ID |
| version_id | uuid | FK -> knowledge_version.id | 版本 ID |
| chunk_index | int | not null | 分片顺序 |
| content | text | not null | 分片内容 |
| summary | text | nullable | 分片摘要 |
| keywords | jsonb | not null default '[]' | 关键词数组 |
| token_count | int | nullable | 分片 token 数 |
| embedding | vector(1536) | nullable | 向量字段，维度按模型调整 |
| metadata | jsonb | not null default '{}' | 过滤扩展字段 |
| created_at | timestamptz | not null | 创建时间 |

索引建议：

- `idx_knowledge_chunk_document_id`
- `idx_knowledge_chunk_version_id`
- `idx_knowledge_chunk_keywords_gin`
- 向量索引：`ivfflat` 或 `hnsw`

### 6.6 retrieval_log

用途：

- 记录一次检索请求的总体信息

字段设计：

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | uuid | PK | 检索日志 ID |
| session_id | uuid | FK -> session.id | 会话 ID |
| query | text | not null | 用户问题 |
| normalized_query | text | nullable | 标准化问题 |
| intent | varchar(32) | not null | 识别出的意图 |
| filters | jsonb | not null default '{}' | 检索过滤条件 |
| retrieval_confidence | numeric(5,4) | nullable | 检索置信度 |
| retrieval_reason | text | nullable | 检索说明 |
| created_at | timestamptz | not null | 创建时间 |

索引建议：

- `idx_retrieval_log_session_id`
- `idx_retrieval_log_created_at`

### 6.7 retrieval_log_chunk

用途：

- 记录一次检索命中的分片及排序

字段设计：

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | uuid | PK | 记录 ID |
| retrieval_log_id | uuid | FK -> retrieval_log.id | 检索日志 ID |
| chunk_id | uuid | FK -> knowledge_chunk.id | 分片 ID |
| rank | int | not null | 排名 |
| score | numeric(8,6) | not null | 综合分数 |
| source_type | varchar(16) | nullable | keyword/vector/hybrid |
| created_at | timestamptz | not null | 创建时间 |

唯一约束建议：

- `(retrieval_log_id, chunk_id)`

### 6.8 response_log

用途：

- 记录回答草稿和最终结果

字段设计：

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | uuid | PK | 回答日志 ID |
| session_id | uuid | FK -> session.id | 会话 ID |
| draft_answer | text | nullable | 模型初稿 |
| final_answer | text | not null | 最终输出 |
| confidence | numeric(5,4) | nullable | 回答置信度 |
| action | varchar(16) | not null | reply/clarify/handoff |
| risk_level | varchar(16) | nullable | low/medium/high |
| risk_tags | jsonb | not null default '[]' | 风险标签 |
| suggested_next_action | varchar(32) | nullable | 下一步建议 |
| metadata | jsonb | not null default '{}' | 扩展信息 |
| created_at | timestamptz | not null | 创建时间 |

索引建议：

- `idx_response_log_session_id`
- `idx_response_log_action`

### 6.9 response_citation

用途：

- 记录回答引用了哪些知识分片

字段设计：

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | uuid | PK | 引用 ID |
| response_log_id | uuid | FK -> response_log.id | 回答日志 ID |
| chunk_id | uuid | FK -> knowledge_chunk.id | 分片 ID |
| citation_order | int | not null | 引用顺序 |
| created_at | timestamptz | not null | 创建时间 |

### 6.10 trace_node_log

用途：

- 记录 Agent 每个节点的执行摘要

字段设计：

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | uuid | PK | Trace 节点 ID |
| session_id | uuid | FK -> session.id | 会话 ID |
| node_name | varchar(64) | not null | 节点名称 |
| input_summary | jsonb | not null default '{}' | 输入摘要 |
| output_summary | jsonb | not null default '{}' | 输出摘要 |
| status | varchar(16) | not null | success/failed/skipped |
| duration_ms | int | nullable | 耗时 |
| error_message | text | nullable | 错误说明 |
| created_at | timestamptz | not null | 创建时间 |

索引建议：

- `idx_trace_node_log_session_id`
- `idx_trace_node_log_node_name`

### 6.11 feedback

用途：

- 记录用户或运营对结果的反馈

字段设计：

| 字段名 | 类型 | 约束 | 说明 |
| --- | --- | --- | --- |
| id | uuid | PK | 反馈 ID |
| session_id | uuid | FK -> session.id | 会话 ID |
| response_log_id | uuid | FK -> response_log.id | 回答日志 ID |
| feedback_type | varchar(16) | not null | helpful/unhelpful/needs_fix |
| comment | text | nullable | 反馈说明 |
| created_at | timestamptz | not null | 创建时间 |

## 7. 建表顺序建议

1. `session`
2. `message`
3. `knowledge_document`
4. `knowledge_version`
5. `knowledge_chunk`
6. `retrieval_log`
7. `retrieval_log_chunk`
8. `response_log`
9. `response_citation`
10. `trace_node_log`
11. `feedback`

## 8. 知识分片策略建议

首期建议：

- 按自然段或逻辑段落分片
- 每片控制在 `300 ~ 800` 中文字符范围内
- 规则类知识可适当更短，避免混入无关内容
- 每个 chunk 保留来源文档、版本、分类、优先级等元信息

## 9. 检索过滤字段建议

以下字段建议冗余到检索查询条件中：

- `category`
- `status`
- `priority`
- `effective_from`
- `effective_to`
- `version_id`

这样可以在语义检索前先完成强规则过滤。

## 10. 索引策略建议

### 10.1 常规索引

- 会话与消息使用 B-Tree 索引
- 日志表按 `session_id` 和 `created_at` 建索引
- 知识表按 `category`、`status`、`effective_from/effective_to` 建索引

### 10.2 文本检索索引

- 对 `knowledge_chunk.content` 建全文索引
- 对 `knowledge_document.title` 建全文或 trigram 索引

### 10.3 向量索引

- 使用 `pgvector`
- 首期数据量较小时可先不建复杂索引
- 数据量增长后使用 `ivfflat` 或 `hnsw`

## 11. 初始化数据建议

MVP 建议准备以下知识规模：

- 商品知识：6~8 条
- 政策知识：8~10 条
- 活动知识：6~8 条
- SOP 知识：6~8 条

每条知识至少有 1 个版本，重要规则类知识可准备 2 个版本模拟版本切换。

## 12. 后续扩展建议

- 增加 `knowledge_audit_log` 记录知识审核流程
- 增加 `agent_run` 统一关联一次完整执行
- 增加 `tool_call_log` 支撑后续工具调用型 Agent
- 增加 `tenant_id` 支撑多租户场景

## 13. 结论

本数据库设计围绕“会话、知识、检索、回答、Trace、反馈”六类核心对象展开，足以支撑当前电商智能客服 Agent 的 MVP 与后续增强版本。首期采用 PostgreSQL + pgvector 是实现复杂度、检索能力和管理能力之间较平衡的方案。

