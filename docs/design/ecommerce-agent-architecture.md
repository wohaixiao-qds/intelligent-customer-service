# 电商智能客服 Agent 系统架构设计文档

## 1. 文档信息

- 文档名称：电商智能客服 Agent 系统架构设计文档
- 版本：v1.0
- 状态：初稿
- 更新时间：2026-06-24
- 关联需求：`../spec/ecommerce-agent-requirements.md`
- 关联选型：`../spec/ecommerce-agent-tech-selection.md`

## 2. 文档目标

本文档用于定义电商智能客服 Agent 系统的整体架构设计，明确系统边界、模块划分、关键流程、数据关系与扩展方式，为后续详细设计与开发落地提供依据。

## 3. 架构目标

- 支撑多智能体协作的客服问答链路
- 支撑知识库的结构化管理、检索与引用溯源
- 支撑回答可控、可观测、可兜底
- 支撑桌面端演示和后续能力扩展
- 在 MVP 阶段控制系统复杂度，优先单体架构

## 4. 系统范围

### 4.1 本系统负责

- 用户问题接入
- 会话上下文管理
- 智能体编排
- 知识库管理
- 混合检索
- 回答生成
- 风控审查
- Trace 记录与日志查询

### 4.2 本系统暂不负责

- 真实订单系统能力调用
- 真实工单系统联动
- 用户画像中心
- 统一权限中心
- 多租户隔离
- 多语言国际化

## 5. 总体架构概览

系统采用前后端分离、单仓管理、单体后端优先的设计。前端负责对话和管理控制台，后端负责 API、Agent 编排和知识检索，数据库同时承载结构化知识、向量索引和业务日志。

```mermaid
flowchart LR
    U["用户 / 运营人员"] --> W["Web Frontend"]
    W --> B["Backend API"]
    B --> O["Orchestrator Layer"]
    O --> R["Retrieval Layer"]
    O --> G["Guardrail Layer"]
    O --> A["Answer Layer"]
    R --> DB["PostgreSQL + pgvector"]
    B --> DB
    O --> M["LLM / Embedding Service"]
    B --> L["Trace & Log Store"]
    L --> DB
```

## 6. 逻辑分层

### 6.1 展示层

职责：

- 提供对话入口
- 提供知识库管理界面
- 提供 Agent Trace 查看界面
- 展示引用来源、风险结果和反馈操作

组成：

- Chat UI
- Knowledge Console
- Trace Console

### 6.2 接口层

职责：

- 接收前端请求
- 进行请求鉴权和参数校验
- 调用应用服务
- 返回结构化响应

组成：

- Chat API
- Knowledge API
- Trace API
- Feedback API

### 6.3 应用编排层

职责：

- 管理会话上下文
- 组织 Agent 执行顺序
- 处理中间态与最终结果
- 执行兜底决策

组成：

- Conversation Service
- Agent Workflow Service
- Handoff Decision Service

### 6.4 智能体能力层

职责：

- 理解问题
- 检索知识
- 生成答案
- 风控审查

组成：

- Orchestrator Agent
- Knowledge Retrieval Agent
- Response Generation Agent
- Guardrail Agent

### 6.5 数据与检索层

职责：

- 存储知识文档和知识片段
- 存储会话与日志
- 执行关键词检索和向量检索
- 支持基于元数据的过滤

组成：

- PostgreSQL
- pgvector
- Full-Text Search
- Log Tables

## 7. 模块划分

### 7.1 Web Frontend

核心职责：

- 发送对话请求
- 展示回复、引用、置信度和建议动作
- 展示一次对话的 Trace 过程
- 提供知识录入、编辑、上下线操作

核心页面：

- 对话页
- 知识库管理页
- Trace 页

### 7.2 Backend API

核心职责：

- 定义 HTTP 接口
- 统一封装业务响应结构
- 调用应用层服务与 Agent 工作流
- 承担日志落库和错误处理

建议接口分组：

- `/api/chat`
- `/api/knowledge`
- `/api/traces`
- `/api/feedback`

### 7.3 Conversation Service

核心职责：

- 维护 session
- 读取最近若干轮消息上下文
- 对追问问题进行上下文拼接
- 将标准化请求发送至 Agent Workflow

### 7.4 Agent Workflow Service

核心职责：

- 执行 Agent 节点顺序
- 维护中间状态对象
- 管理失败和兜底路径
- 输出 FinalResponse

### 7.5 Retrieval Service

核心职责：

- 执行知识域过滤
- 执行关键词召回
- 执行向量召回
- 合并结果并重排
- 输出候选知识片段

### 7.6 Answer Service

核心职责：

- 将用户问题与知识证据组装为 Prompt
- 调用模型生成客服回复
- 附带引用来源和置信度

### 7.7 Guardrail Service

核心职责：

- 审查回答是否越权
- 审查是否脱离知识证据
- 根据规则决定 reply、clarify、handoff

### 7.8 Knowledge Management Service

核心职责：

- 管理知识文档生命周期
- 管理知识分片
- 管理版本、生效时间、状态和优先级

### 7.9 Trace & Logging Service

核心职责：

- 记录每个 Agent 节点的输入输出摘要
- 记录检索命中结果
- 记录最终答案和风险标签
- 支持前端查询展示

## 8. 多智能体执行架构

系统对外提供统一客服能力，对内采用多 Agent 协作模式。

```mermaid
flowchart TD
    Q["User Query"] --> O["Orchestrator Agent"]
    O --> I["Intent Classification"]
    I --> K["Knowledge Retrieval Agent"]
    K --> S["Hybrid Search"]
    S --> R["Rerank & Merge"]
    R --> A["Response Generation Agent"]
    A --> G["Guardrail Agent"]
    G --> D{"Decision"}
    D -- "reply" --> F["Final Response"]
    D -- "clarify" --> C["Clarification Response"]
    D -- "handoff" --> H["Handoff Suggestion"]
```

### 8.1 Orchestrator Agent

负责：

- 识别问题意图
- 判断问题是否需要澄清
- 决定调用哪些后续节点
- 汇总结果

### 8.2 Knowledge Retrieval Agent

负责：

- 选择知识域
- 生成检索条件
- 召回候选知识片段
- 返回检索证据和置信度

### 8.3 Response Generation Agent

负责：

- 基于知识片段生成客服回答
- 保留企业客服风格
- 输出引用来源和建议动作

### 8.4 Guardrail Agent

负责：

- 检查证据不足
- 检查规则冲突
- 检查敏感承诺
- 输出最终动作建议

## 9. 核心时序设计

### 9.1 用户提问主流程

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant API as Backend API
    participant C as Conversation Service
    participant WF as Agent Workflow
    participant RET as Retrieval Service
    participant LLM as Model Service
    participant DB as PostgreSQL

    U->>F: 输入问题
    F->>API: POST /api/chat
    API->>C: 读取会话上下文
    C->>DB: 查询最近消息
    DB-->>C: 返回上下文
    C->>WF: 构造 AgentRequest
    WF->>LLM: 意图识别 / 路由判断
    LLM-->>WF: 意图结果
    WF->>RET: 检索知识
    RET->>DB: 关键词过滤 + 向量检索
    DB-->>RET: 返回候选知识
    RET-->>WF: 返回 Top-K 片段
    WF->>LLM: 基于知识生成回答
    LLM-->>WF: 返回回答草稿
    WF->>LLM: 风控审查
    LLM-->>WF: 审查结果
    WF->>DB: 写入会话、日志、Trace
    WF-->>API: FinalResponse
    API-->>F: 回复结果
    F-->>U: 展示答案、来源、置信度
```

### 9.2 知识录入与发布流程

```mermaid
sequenceDiagram
    participant O as Operator
    participant F as Frontend
    participant API as Backend API
    participant KM as Knowledge Management
    participant DB as PostgreSQL
    participant EMB as Embedding Service

    O->>F: 新增或编辑知识
    F->>API: POST /api/knowledge
    API->>KM: 校验字段与状态
    KM->>DB: 写入 knowledge_document
    KM->>KM: 执行分片
    KM->>EMB: 生成向量
    EMB-->>KM: 返回 embedding
    KM->>DB: 写入 knowledge_chunk
    KM-->>API: 返回发布结果
    API-->>F: 更新成功
```

### 9.3 Trace 查询流程

```mermaid
sequenceDiagram
    participant O as Operator
    participant F as Frontend
    participant API as Backend API
    participant T as Trace Service
    participant DB as PostgreSQL

    O->>F: 打开某次对话 Trace
    F->>API: GET /api/traces/{sessionId}
    API->>T: 查询链路数据
    T->>DB: 查询 trace / retrieval / response logs
    DB-->>T: 返回日志明细
    T-->>API: TraceViewModel
    API-->>F: 返回 Trace 详情
```

## 10. 数据架构设计

### 10.1 核心实体

- 会话
- 消息
- 知识文档
- 知识片段
- 检索日志
- 回答日志
- Trace 节点日志
- 用户反馈

### 10.2 数据关系图

```mermaid
erDiagram
    SESSION ||--o{ MESSAGE : contains
    SESSION ||--o{ RETRIEVAL_LOG : has
    SESSION ||--o{ RESPONSE_LOG : has
    SESSION ||--o{ TRACE_NODE_LOG : has
    SESSION ||--o{ FEEDBACK : has
    KNOWLEDGE_DOCUMENT ||--o{ KNOWLEDGE_CHUNK : split_into
    KNOWLEDGE_DOCUMENT ||--o{ KNOWLEDGE_VERSION : versioned_as
    RESPONSE_LOG }o--o{ KNOWLEDGE_CHUNK : cites
    RETRIEVAL_LOG }o--o{ KNOWLEDGE_CHUNK : retrieves
```

### 10.3 核心表建议

#### session

- `id`
- `user_id`
- `channel`
- `status`
- `created_at`
- `updated_at`

#### message

- `id`
- `session_id`
- `role`
- `content`
- `metadata`
- `created_at`

#### knowledge_document

- `id`
- `title`
- `category`
- `source`
- `status`
- `priority`
- `effective_from`
- `effective_to`
- `current_version`
- `updated_at`

#### knowledge_version

- `id`
- `document_id`
- `version`
- `content`
- `change_summary`
- `published_at`
- `is_active`

#### knowledge_chunk

- `id`
- `document_id`
- `version_id`
- `chunk_index`
- `content`
- `keywords`
- `embedding`
- `token_count`
- `created_at`

#### retrieval_log

- `id`
- `session_id`
- `query`
- `intent`
- `filters`
- `retrieval_confidence`
- `created_at`

#### retrieval_log_chunk

- `id`
- `retrieval_log_id`
- `chunk_id`
- `rank`
- `score`

#### response_log

- `id`
- `session_id`
- `draft_answer`
- `final_answer`
- `confidence`
- `action`
- `risk_level`
- `created_at`

#### response_citation

- `id`
- `response_log_id`
- `chunk_id`
- `citation_order`

#### trace_node_log

- `id`
- `session_id`
- `node_name`
- `input_summary`
- `output_summary`
- `status`
- `duration_ms`
- `created_at`

#### feedback

- `id`
- `session_id`
- `response_log_id`
- `feedback_type`
- `comment`
- `created_at`

## 11. 检索架构设计

系统采用混合检索架构，兼顾规则性知识和语义理解能力。

### 11.1 检索流程

1. 对用户问题进行标准化
2. 根据意图确定知识域
3. 根据状态、生效时间、版本和优先级做元数据过滤
4. 执行关键词召回
5. 执行向量召回
6. 合并候选集
7. 按规则进行重排
8. 返回 Top-K 片段

### 11.2 重排因素

- 相似度分数
- 分类匹配度
- 优先级
- 生效时间
- 知识状态
- 是否为最新版本

### 11.3 为什么采用混合检索

- 商品问题更依赖语义匹配
- 规则问题更依赖结构化过滤
- 活动问题更依赖时效和优先级

## 12. Prompt 与模型调用架构

### 12.1 模型调用类型

- 分类调用
- 回答生成调用
- 风控审查调用
- 可选的 Query Rewrite 调用

### 12.2 Prompt 组织原则

- 分类 Prompt 与回答 Prompt 分离
- 回答 Prompt 必须包含知识证据
- 风控 Prompt 必须包含风险规则和回答草稿
- 输出结构尽量 JSON 化

### 12.3 输出约束

- 必须返回置信度
- 必须返回建议动作
- 必须返回引用来源
- 不得返回未命中的虚构规则

## 13. 接口架构建议

### 13.1 Chat API

- `POST /api/chat`
- `GET /api/chat/{sessionId}`

### 13.2 Knowledge API

- `GET /api/knowledge`
- `POST /api/knowledge`
- `PUT /api/knowledge/{id}`
- `POST /api/knowledge/{id}/publish`
- `POST /api/knowledge/{id}/disable`

### 13.3 Trace API

- `GET /api/traces/{sessionId}`
- `GET /api/traces`

### 13.4 Feedback API

- `POST /api/feedback`

## 14. 异常与兜底设计

### 14.1 知识命中不足

处理方式：

- 生成澄清问题
- 或建议转人工

### 14.2 知识冲突

处理方式：

- 优先使用高优先级、有效期内、最新版本知识
- 记录冲突日志

### 14.3 模型输出不合规

处理方式：

- 由 Guardrail 拦截
- 替换为受控话术

### 14.4 外部模型调用失败

处理方式：

- 返回通用兜底答复
- 记录错误日志

## 15. 非功能架构要求

### 15.1 可扩展性

- Agent 节点设计应支持增加新角色
- 检索模块应支持替换为独立搜索引擎
- 模型调用层应支持更换模型供应商

### 15.2 可观测性

- 每个节点记录开始、结束和摘要
- 每次回答记录引用知识
- 支持基于 session 回放执行过程

### 15.3 安全性

- 后端校验知识发布字段
- 敏感场景统一走风控规则
- 日志中避免记录不必要的敏感信息

## 16. 部署架构建议

MVP 阶段建议采用单机容器化部署：

- `frontend`：Next.js
- `backend`：FastAPI
- `postgres`：PostgreSQL + pgvector

```mermaid
flowchart LR
    N["Nginx / App Gateway"] --> FE["Frontend Container"]
    N --> BE["Backend Container"]
    BE --> PG["PostgreSQL + pgvector"]
    BE --> AI["LLM / Embedding API"]
```

## 17. 演进路线建议

### 17.1 MVP 阶段

- 单体后端
- 单数据库
- 逻辑多 Agent
- 混合检索
- 基础 Trace

### 17.2 增强阶段

- 更强的 reranker
- 更细粒度的风险规则
- 支持外部业务系统接入
- 增加知识审核流

### 17.3 生产化阶段

- 拆分检索服务
- 接入缓存
- 增加权限与审计
- 增加更完整的观测与告警

## 18. 最终结论

该系统适合采用“前后端分离 + 单体后端优先 + PostgreSQL 混合检索 + 多 Agent 逻辑编排”的架构方案。该方案能够在复杂度可控的前提下，完整支撑电商智能客服场景中对知识管理、智能体协作、回答生成、风控兜底和 Trace 可视化的核心要求。

