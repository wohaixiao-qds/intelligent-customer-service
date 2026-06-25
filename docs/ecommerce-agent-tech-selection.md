# 电商智能客服 Agent 技术选型文档

## 1. 文档信息

- 文档名称：电商智能客服 Agent 技术选型文档
- 版本：v1.0
- 状态：初稿
- 更新时间：2026-06-24
- 关联文档：`docs/ecommerce-agent-requirements.md`

## 2. 选型目标

本技术方案服务于电商智能客服 Agent 的首期版本建设，重点满足以下目标：

- 支撑多智能体协作链路
- 支撑多知识库管理与检索
- 支撑可追溯、可控的回答生成
- 支撑 Agent Trace、日志与调试能力
- 控制实现复杂度，优先满足 MVP 演示与后续扩展

## 3. 总体技术原则

- 优先选择成熟、主流、生态完善的技术
- 优先保证 Agent 与知识库能力的实现效率
- 优先支持结构化数据、可追溯日志与快速迭代
- MVP 阶段避免过早引入复杂分布式基础设施
- 架构上预留扩展点，但实现上保持单体优先

## 4. 总体架构建议

建议采用前后端分离但单仓管理的架构：

1. 前端负责对话页、知识库管理页、Agent Trace 页
2. 后端负责 API、智能体编排、知识检索、日志记录
3. 数据层负责结构化知识存储、向量检索和业务日志
4. 模型层负责意图识别、回答生成和风控审查

推荐形态：

- Web 前端：1 个项目
- AI/API 后端：1 个项目
- PostgreSQL：1 个数据库
- 向量检索能力：基于 PostgreSQL 扩展
- 可观测系统：按 MVP 复杂度选择轻量接入

## 5. 分层技术选型

### 5.1 前端层

#### 推荐技术

- `Next.js`
- `TypeScript`
- `Tailwind CSS`
- `shadcn/ui`
- `ECharts` 或 `Recharts`

#### 选型理由

- Next.js 适合同时承载对话页和后台管理页
- TypeScript 适合定义会话、知识、检索、Trace 等结构化对象
- Tailwind CSS 和 shadcn/ui 能快速搭建企业级演示界面
- 图表库可用于展示检索链路、命中情况和风险结果

#### 承载模块

- 对话页
- 知识库管理页
- Agent Trace 页
- 日志查看页

### 5.2 后端 API 层

#### 推荐技术

- `FastAPI`
- `Pydantic`
- `SQLAlchemy`
- `Alembic`

#### 选型理由

- FastAPI 非常适合构建 AI 场景下的结构化接口
- Pydantic 适合定义 Agent 间输入输出协议
- SQLAlchemy 适合管理知识、日志、版本等数据库对象
- Alembic 适合后续演进知识表结构和日志表结构

#### 承载模块

- 对话接口
- 知识库管理接口
- 检索接口
- Trace 查询接口
- 日志接口

### 5.3 智能体编排层

#### 推荐技术

- `LangGraph`
- `OpenAI Python SDK`
- 可选：`LiteLLM`

#### 选型理由

- LangGraph 适合多节点、有状态、可分支的 Agent 流程
- 能清晰表达 Orchestrator、Retrieval、Response、Guardrail 四类角色
- 更容易做 Agent Trace 与状态回放
- OpenAI SDK 适合快速接入通用大模型能力
- LiteLLM 可作为后续模型切换层，但 MVP 可选不接

#### 对应智能体

- `Orchestrator Agent`
- `Knowledge Retrieval Agent`
- `Response Generation Agent`
- `Guardrail Agent`

### 5.4 知识库与检索层

#### 推荐技术

- `PostgreSQL`
- `pgvector`
- `PostgreSQL Full-Text Search`
- 可选：`pg_trgm`

#### 选型理由

- PostgreSQL 同时支持结构化业务字段与知识管理
- pgvector 可用于语义向量检索
- Full-Text Search 可用于关键词检索
- pg_trgm 可增强模糊搜索效果
- 这一组合适合构建混合检索能力，满足知识检索要求

#### 支撑能力

- 知识文档存储
- 知识片段存储
- 版本与状态管理
- 生效时间过滤
- 关键词检索
- 语义检索
- 混合排序

### 5.5 Embedding 与重排层

#### 推荐技术

- Embedding：`text-embedding-3-small` 或同类模型
- 可选开源替代：`bge-small-zh`、`bge-base-zh`
- Reranker：首期可先用规则重排，后续引入 reranker 模型

#### 选型理由

- 首期目标是快速可用，托管式 embedding 更省时间
- 如需离线演示或成本控制，可切换到开源 embedding
- 重排先做轻量版，优先实现“按分类、时效、优先级、相似度”排序

### 5.6 可观测与日志层

#### 推荐技术

- `Langfuse`
- `OpenTelemetry`
- `PostgreSQL`

#### 选型理由

- Langfuse 适合记录 prompt、模型调用、链路过程和评估信息
- OpenTelemetry 适合统一埋点与后续扩展
- PostgreSQL 用于沉淀业务日志和 Trace 摘要

#### 记录内容

- 用户问题
- 会话上下文摘要
- 意图识别结果
- 路由决策
- 命中知识片段
- 最终回答
- 风险标签
- 置信度
- 用户反馈

### 5.7 工程化与部署层

#### 推荐技术

- `Docker Compose`
- `pnpm` 或 `npm`
- `pytest`
- `Playwright`
- `ruff`
- `eslint`
- `prettier`

#### 选型理由

- Docker Compose 适合一键启动前端、后端和数据库
- pytest 适合后端逻辑、检索逻辑和 Agent 编排测试
- Playwright 适合验证对话与后台页面主流程
- ruff、eslint、prettier 适合控制代码质量

## 6. 推荐的技术栈组合

### 6.1 推荐方案 A

适用目标：

- 优先快速做出完整可演示版本
- 后续可能接真实大模型能力

技术栈：

- 前端：`Next.js + TypeScript + Tailwind CSS + shadcn/ui`
- 后端：`FastAPI + Pydantic + SQLAlchemy`
- Agent：`LangGraph + OpenAI SDK`
- 数据库：`PostgreSQL + pgvector`
- 检索：`关键词检索 + 向量检索 + 规则重排`
- 观测：`Langfuse + PostgreSQL`
- 部署：`Docker Compose`

结论：

- 这是最推荐的首期方案

### 6.2 备选方案 B

适用目标：

- 团队更偏向前后端统一 JavaScript 技术栈

技术栈：

- 前端：`Next.js`
- 后端：`NestJS`
- Agent：`LangChain JS` 或自定义编排
- 数据库：`PostgreSQL + pgvector`

结论：

- 可行，但在 AI 编排生态和资料成熟度上略弱于 Python 方案

## 7. 模块与技术映射

### 7.1 对话模块

功能：

- 用户输入问题
- 展示回答、引用和建议动作

技术：

- Next.js
- FastAPI
- Web API / REST API

### 7.2 智能体编排模块

功能：

- 意图识别
- 任务分发
- 结果汇总

技术：

- LangGraph
- OpenAI SDK
- Pydantic

### 7.3 知识检索模块

功能：

- 多知识库过滤
- 关键词召回
- 向量召回
- 结果重排

技术：

- PostgreSQL
- pgvector
- Full-Text Search

### 7.4 回答生成模块

功能：

- 基于证据生成客服回复
- 引用来源输出
- 置信度输出

技术：

- OpenAI SDK
- Prompt Template
- Pydantic 输出约束

### 7.5 风控模块

功能：

- 检查越权承诺
- 检查证据不足
- 输出兜底动作

技术：

- LangGraph 节点
- 规则引擎
- 模型审查 Prompt

### 7.6 知识管理模块

功能：

- 知识新增、编辑、上下线
- 分类、标签、版本和时效管理

技术：

- Next.js
- FastAPI
- PostgreSQL
- SQLAlchemy

### 7.7 Trace 与日志模块

功能：

- 查看一次链路执行过程
- 查看命中知识和风险审查结果

技术：

- Langfuse
- PostgreSQL
- ECharts 或 Recharts

## 8. 数据存储建议

建议统一采用 PostgreSQL 作为首期主存储。

### 8.1 存储内容

- 会话记录
- 知识文档
- 知识片段
- 知识标签与版本
- 检索日志
- 回答日志
- 用户反馈

### 8.2 原因

- 结构化能力强
- 可直接支持后台管理需求
- 易于做查询、过滤、排序和统计
- 搭配 pgvector 即可满足 MVP 的语义检索需求

## 9. 检索方案建议

推荐采用混合检索方案：

1. 先按知识域做过滤
2. 再做关键词检索
3. 再做向量检索
4. 汇总候选结果
5. 根据相似度、优先级、时效、状态进行重排

### 9.1 为什么不用纯向量检索

- 规则类知识对版本、时效和优先级要求高
- 纯向量检索不擅长处理强规则过滤
- 活动规则、退换货政策更适合结构化过滤与语义召回结合

### 9.2 为什么不用单独向量数据库

- MVP 阶段数据量有限
- PostgreSQL + pgvector 足以支撑
- 可减少系统复杂度和部署成本

## 10. 模型能力建议

### 10.1 需要的模型能力

- 问题理解与分类
- 回答生成
- 风险审查
- 可选的 query rewrite

### 10.2 推荐方式

- 首期统一使用一个主模型完成分类、生成、审查
- 后续根据成本和效果再拆分模型能力

### 10.3 原因

- MVP 先追求链路完整
- 先验证产品流程，再优化模型成本结构

## 11. MVP 技术边界

首期建议只实现以下技术范围：

- 单体后端服务
- 单个 PostgreSQL 数据库
- pgvector 混合检索
- 4 个逻辑 Agent
- 1 个对话页
- 1 个知识管理页
- 1 个 Trace 页
- 轻量日志与埋点

首期不建议引入：

- 微服务拆分
- Kafka 或消息队列
- Kubernetes
- 独立 Elasticsearch 集群
- 独立向量数据库
- 复杂权限中心

## 12. 风险与注意事项

### 12.1 技术风险

- 知识分片策略不合理会影响检索效果
- 意图分类不准确会导致错误路由
- Prompt 缺乏约束时会出现幻觉和过度承诺
- Trace 记录不完整会影响调试与演示

### 12.2 应对建议

- 尽早定义知识分片策略和元数据结构
- 将高风险问题接入规则兜底
- 所有回答必须附带知识来源
- 对每个 Agent 节点记录输入输出摘要

## 13. 建议的开发顺序

1. 搭建 PostgreSQL、知识表结构和知识录入能力
2. 实现基础检索链路
3. 实现 Orchestrator、Retrieval、Response、Guardrail 四个 Agent 节点
4. 打通对话主流程
5. 补充 Trace 页面和日志展示
6. 优化检索排序、风控与前端体验

## 14. 最终建议

对于当前这份需求，推荐采用以下主方案：

- 前端：`Next.js + TypeScript + Tailwind CSS + shadcn/ui`
- 后端：`FastAPI + Pydantic + SQLAlchemy`
- 智能体：`LangGraph + OpenAI SDK`
- 数据库：`PostgreSQL + pgvector`
- 检索：`关键词检索 + 向量检索 + 规则重排`
- 观测：`Langfuse + PostgreSQL`
- 部署：`Docker Compose`

这套方案在实现效率、可演示性、可扩展性和复杂度控制之间最平衡，适合作为电商智能客服 Agent 项目的首期技术方案。

