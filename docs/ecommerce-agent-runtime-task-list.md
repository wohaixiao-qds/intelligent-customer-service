# 电商客服 Agent 企业级 Runtime 改造任务单

## 1. 文档信息

- 文档名称：电商客服 Agent 企业级 Runtime 改造任务单
- 版本：v1.1
- 状态：执行稿
- 更新时间：2026-06-24
- 关联文档：
  - `docs/ecommerce-agent-enterprise-runtime-review.md`
  - `docs/ecommerce-agent-architecture.md`
  - `docs/ecommerce-agent-task-list.md`

## 2. 文档目的

本文档用于将企业级 Runtime 评审结论拆解为可执行开发任务，重点覆盖：

- `runtime` 重构
- `context` 与 `memory` 接入
- `decision gate`
- `tool` 分支
- `trace` 增强
- `harness` 基础设施
- `agent example` 规范化

这份任务单默认当前仓库已有：

- 多租户与基础鉴权
- 基础聊天、知识库、检索、Trace 主链路
- 现有 MVP 版 `agent_workflow`

因此这里的任务不是“从零搭项目”，而是“从现有 MVP 升级到企业级 P0/P1 Runtime”。

## 3. 优先级与状态说明

优先级：

- `P0`：必须优先完成，直接决定 Runtime 是否成立
- `P1`：重要增强，决定系统是否可稳定演进
- `P2`：体系化增强，决定长期可运营性

状态：

- `todo`
- `doing`
- `done`

## 4. 总任务视图

| 编号 | 模块 | 任务 | 优先级 | 前置依赖 | 状态 |
| --- | --- | --- | --- | --- | --- |
| R001 | Runtime | 拆分现有 `agent_workflow` 为多模块 runtime | P0 | 无 | done |
| R002 | Runtime | 定义统一 `AgentState` 与节点输入输出 contract | P0 | R001 | done |
| R003 | Context | 实现 `Context Layer` 与 `context_builder` | P0 | R002 | done |
| R004 | Memory | 新增 `conversation_state` 表与读写服务 | P0 | R002 | done |
| R005 | Memory | 接入 `recent_messages + conversation_state` 到 runtime | P0 | R003,R004 | done |
| R006 | Routing | 重构 router，输出 `intent/scenario/confidence` | P0 | R003,R005 | done |
| R007 | Decision | 新增 `decision_gate`，支持 `reply/clarify/tool/handoff` | P0 | R006 | done |
| R008 | Tool | 定义 tool contract 与统一执行器 | P0 | R002,R007 | done |
| R009 | Tool | 实现 `order/logistics/refund/ticket` 四个 mock tool | P0 | R008 | done |
| R010 | Loop | 在 runtime 中实现有界 agent loop | P0 | R007,R008,R009 | done |
| R011 | Retrieval | 将 retrieval 改造为证据节点而非直接回答入口 | P0 | R010 | done |
| R012 | Evidence | 新增 `evidence_judge` 节点 | P0 | R011 | done |
| R013 | Answer | 新增 `answer/clarify/handoff` builder 分支 | P0 | R007,R012 | done |
| R014 | Guardrail | 重构 guardrail，输出 `risk + final_action` | P0 | R013 | done |
| R015 | Trace | 扩展 trace，记录 `decision_reason/tool_calls/evidence_status` | P0 | R010,R013,R014 | done |
| R016 | Data | 新增 `tool_call_log` 表 | P0 | R008 | done |
| R017 | Data | 扩展响应/trace 日志模型，保存决策与 handoff 信息 | P0 | R015 | done |
| R018 | API | 扩展 `POST /api/chat` 响应结构 | P0 | R013,R015 | done |
| R019 | API | 新增 `GET /api/sessions/{id}/state` | P1 | R004,R005 | done |
| R020 | Prompt | 新增 prompt registry 与模板目录 | P1 | R001 | done |
| R021 | Policy | 抽离 rule/policy/tool policy 配置 | P1 | R007,R014,R020 | done |
| R022 | Harness | 新增 scenario dataset schema | P1 | R002 | done |
| R023 | Harness | 实现 harness runner 与 tool mocks 接口 | P1 | R009,R022 | done |
| R024 | Harness | 实现 rule-based judge 与回归报告 | P1 | R023 | done |
| R025 | Eval | 建立首批标准客服场景集 | P1 | R022 | done |
| R026 | Test | 编写 runtime 主链路测试 | P1 | R010,R013,R014 | done |
| R027 | Test | 编写 context/memory 回归测试 | P1 | R004,R005,R019 | done |
| R028 | Agent Spec | 为 Router/Decision/Tool/Answer/Guardrail 产出示例规范 | P1 | R006,R007,R008,R013,R014 | done |
| R029 | Handoff | 新增 handoff payload 与人工接管摘要结构 | P1 | R013,R017 | done |
| R030 | Ops | 增加 runtime timeout/retry/fallback 配置项 | P1 | R010,R021 | done |
| R031 | Summary | 新增 `conversation_summary` 表与摘要策略 | P2 | R004,R005 | done |
| R032 | Harness | 增加历史 case replay 能力 | P2 | R023,R024 | done |
| R033 | Eval | 增加指标面板数据输出接口 | P2 | R024,R025 | done |
| R034 | Prompt | 增加 prompt 版本发布与灰度 | P2 | R020 | done |
| R035 | Ops | 增加模型路由和成本控制 | P2 | R020,R030 | done |

## 5. P0 冲刺任务

### 5.1 Runtime 基座

| 编号 | 任务 | 交付结果 | 主要改动位置 |
| --- | --- | --- | --- |
| R001 | 拆分现有 `agent_workflow` 为多模块 runtime | 不再由单文件承载所有节点逻辑 | `server/app/services/agents/` |
| R002 | 定义统一 `AgentState` 与节点 contract | 节点输入输出结构固定，可复用 | `server/app/services/agents/state.py` |
| R010 | 实现有界 agent loop | 支持 tool 后回流 decision，支持最大迭代次数 | `server/app/services/agents/runtime.py` |

### 5.2 Context 与 Memory

| 编号 | 任务 | 交付结果 | 主要改动位置 |
| --- | --- | --- | --- |
| R003 | 实现 `Context Layer` | 能把消息、历史和状态组装成工作上下文 | `server/app/services/agents/context_builder.py` |
| R004 | 新增 `conversation_state` 表 | 会话有结构化状态持久化 | `server/alembic/versions/*`、`server/app/models/` |
| R005 | 接入 context 和 state | runtime 不再只看当前单轮 `message` | `server/app/services/chat_service.py`、`runtime.py` |

### 5.3 Routing、Decision 与 Tool

| 编号 | 任务 | 交付结果 | 主要改动位置 |
| --- | --- | --- | --- |
| R006 | 重构 router | 输出 `intent/scenario/confidence` | `server/app/services/agents/router.py` |
| R007 | 新增 decision gate | 系统可显式输出 `reply/clarify/tool/handoff` | `server/app/services/agents/decision.py` |
| R008 | 定义 tool contract | 所有 tool 使用统一调用协议 | `server/app/services/tools/base.py` |
| R009 | 实现四个 mock tool | 订单/物流/退款/工单场景可跑通 | `server/app/services/tools/*.py` |

### 5.4 Retrieval、Evidence、Answer、Guardrail

| 编号 | 任务 | 交付结果 | 主要改动位置 |
| --- | --- | --- | --- |
| R011 | 改造 retrieval | retrieval 只负责证据，不直接决定回答 | `server/app/services/agents/retrieval.py` |
| R012 | 新增 evidence judge | 证据不足时不再强答 | `server/app/services/agents/evidence.py` |
| R013 | 拆分 builder | reply/clarify/handoff 三条输出路径明确 | `server/app/services/agents/response.py` |
| R014 | 重构 guardrail | guardrail 可覆盖 answer 后最终动作调整 | `server/app/services/agents/guardrail.py` |

### 5.5 Trace、数据模型与接口

| 编号 | 任务 | 交付结果 | 主要改动位置 |
| --- | --- | --- | --- |
| R015 | 扩展 trace | trace 可解释“为什么这样决策” | `server/app/services/chat_service.py`、`server/app/schemas/trace.py` |
| R016 | 新增 `tool_call_log` 表 | tool 调用可追踪 | `server/alembic/versions/*`、`server/app/models/` |
| R017 | 扩展响应/trace 日志模型 | 落库 `decision_reason`、`handoff_reason` 等字段 | `server/app/models/chat.py` |
| R018 | 扩展聊天响应结构 | API 可返回更完整 runtime 结果 | `server/app/schemas/chat.py`、`server/app/api/routes/chat.py` |

## 6. P1 增强任务

### 6.1 API、Prompt、Policy

| 编号 | 任务 | 交付结果 |
| --- | --- | --- |
| R019 | 新增 `GET /api/sessions/{id}/state` | 可查看结构化会话状态 |
| R020 | 新增 prompt registry | prompt 模板和版本可集中管理 |
| R021 | 抽离 rule/policy/tool policy | 决策、风控、tool 权限不再硬编码 |

当前状态：

- `R019` 已完成：支持查询结构化会话状态
- `R020` 已完成：新增 `server/app/prompts/` registry、renderer 与模板目录
- `R021` 已完成：新增 `server/app/policies/`，router/decision/evidence/guardrail/tool planner 已改为读配置

### 6.2 Harness 与 Evaluation

| 编号 | 任务 | 交付结果 |
| --- | --- | --- |
| R022 | 定义 scenario dataset schema | case 可结构化描述 |
| R023 | 实现 harness runner | 可批量跑场景并注入 mock tools |
| R024 | 实现 rule-based judge 与报告 | 有基础回归能力 |
| R025 | 建立首批标准场景集 | 至少覆盖订单、物流、退款、售后、投诉 |

### 6.3 测试与规范

| 编号 | 任务 | 交付结果 |
| --- | --- | --- |
| R026 | 编写 runtime 主链路测试 | P0 runtime 有自动化保护 |
| R027 | 编写 context/memory 测试 | 多轮上下文不再靠手工验证 |
| R028 | 产出 agent example spec | 每类 agent 有标准输入输出示例 |
| R029 | handoff payload 规范化 | 人工交接摘要具备固定结构 |
| R030 | 增加 timeout/retry/fallback 配置 | runtime 基础控制能力可配置 |
| R031 | 新增 conversation summary | 长会话会压缩为摘要 + 最近消息窗口 |
| R032 | 增加历史 case replay | 可逐轮回放真实 bad case |
| R033 | 增加评测指标输出接口 | 提供 dashboard 可消费的总览与趋势数据 |

当前状态：

- `R029` 已完成：runtime 可生成结构化 `handoff_payload`，并已接入 chat response、trace、conversation state 与 ticket `extra_metadata`
- `R028` 已完成：新增 `docs/ecommerce-agent-agent-example-spec.md`，沉淀 Router/Decision/Tool Planning/Answer/Guardrail 的标准输入输出示例
- `R030` 已完成：runtime 已支持可配置 `timeout/retry/fallback`，tool executor 与 decision fallback 已接入 policy
- `R031` 已完成：新增 `conversation_summary` 表、summary store 和上下文摘要注入逻辑，长会话会自动压缩旧消息
- `R032` 已完成：新增 `server/tests/harness/replays/`、逐轮 replay runner 与 judge，可回放真实多轮 bad case
- `R033` 已完成：新增 `GET /api/evals/metrics`，输出总览、按日趋势和按场景拆分指标
- `R034` 已完成：新增 prompt 发布/灰度 registry 与 `GET/POST /api/prompts` 管理接口，runtime 已支持按 session 稳定分流
- `R035` 已完成：新增 model router 与成本预算策略，runtime/trace/log 已输出 `model_route` 和预算动作

## 7. P2 体系化任务

| 编号 | 任务 | 交付结果 |
| --- | --- | --- |
| R031 | 新增 `conversation_summary` 表与摘要策略 | 长会话可压缩 |
| R032 | 增加历史 case replay | 可回放真实 bad case |
| R033 | 增加评测指标输出接口 | 可做基础 dashboard |
| R034 | 增加 prompt 版本发布与灰度 | Prompt 治理闭环形成 |
| R035 | 增加模型路由和成本控制 | Runtime 进入可运营阶段 |

## 8. 推荐实施顺序

建议按 4 个里程碑推进。

### 里程碑 1：Runtime 可重构

目标：

- 从单文件 workflow 升级为模块化 runtime
- 有统一 state
- 有 agent loop

对应任务：

- `R001`
- `R002`
- `R010`

### 里程碑 2：上下文与决策闭环

目标：

- 上下文真正进入 runtime
- 有结构化 memory
- 可以基于 decision gate 决定答复、澄清、工具、转人工

对应任务：

- `R003`
- `R004`
- `R005`
- `R006`
- `R007`

### 里程碑 3：工具与证据闭环

目标：

- 实时业务查询优先走 tool
- retrieval 变成证据节点
- evidence judge 避免强答

对应任务：

- `R008`
- `R009`
- `R011`
- `R012`
- `R013`
- `R014`

### 里程碑 4：可观测与可回归

目标：

- trace 能解释决策
- tool 调用可追踪
- harness 可以批量验证回归

对应任务：

- `R015`
- `R016`
- `R017`
- `R018`
- `R022`
- `R023`
- `R024`
- `R025`
- `R026`
- `R027`

## 9. 第一批必须启动的任务

如果现在要开始真正做事，建议第一批只启动这 8 个：

1. `R001` 拆分现有 `agent_workflow`
2. `R002` 定义 `AgentState`
3. `R003` 实现 `Context Layer`
4. `R004` 新增 `conversation_state` 表
5. `R006` 重构 router
6. `R007` 新增 decision gate
7. `R008` 定义 tool contract
8. `R010` 实现 agent loop

原因：

- 这 8 个任务构成企业级 Runtime 的最小骨架
- 如果不先完成它们，后续 tool、trace、harness 都只能堆在旧架构上

## 10. 建议的目录落位

### 10.1 Runtime

```text
server/app/services/agents/
  runtime.py
  state.py
  context_builder.py
  router.py
  decision.py
  retrieval.py
  evidence.py
  answer.py
  clarify.py
  handoff.py
  guardrail.py
```

### 10.2 Tool

```text
server/app/services/tools/
  base.py
  order_query.py
  logistics_query.py
  refund_query.py
  ticket_create.py
```

### 10.3 Memory

```text
server/app/services/memory/
  state_store.py
  recent_messages.py
  fact_extractor.py
  slot_filling.py
  summary_store.py
```

### 10.4 Harness

```text
server/tests/harness/
  scenarios/
    order_tracking.yaml
    refund_policy.yaml
    after_sales_handoff.yaml
  tool_mocks.py
  runner.py
  judges.py
  test_runtime_harness.py
```

## 11. 验收标准

### 11.1 P0 Runtime 验收

- 同一 session 内，系统可继承上轮 `order_id`、`product_name` 等槽位
- “订单到哪了”类问题优先走 tool，而不是误命中 SOP
- retrieval 无充分证据时，系统输出 clarify，而不是强答
- tool 结果返回后，系统会重新进入 decision，而不是直接拼答案
- trace 页面可看到 `decision_reason`、`tool_calls`、`evidence_status`

### 11.2 P1 Harness 验收

- 至少 10 个标准客服场景可批量回放
- 改动 router/decision 后可一键跑回归
- harness 报告可指出：
  - intent 是否正确
  - action 是否正确
  - 是否调用了错误 tool
  - 是否引用了禁止知识

## 12. 结论

这份任务单将“企业级客服 Agent Runtime 改造”拆成了可以直接排期执行的任务集合。

一句话总结：

先把 `runtime + context + memory + decision + tool + loop` 做对，再把 `trace + harness + evaluation` 做完整。
