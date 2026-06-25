# 电商客服 Agent 企业级 Runtime 评审与改造蓝图

## 1. 文档信息

- 文档名称：电商客服 Agent 企业级 Runtime 评审与改造蓝图
- 版本：v1.0
- 状态：评审稿
- 更新时间：2026-06-24
- 适用范围：当前仓库 `intelligent-customer-service`

## 2. 文档目的

本文档用于沉淀当前关于企业级客服 Agent 设计的讨论结论，重点回答以下问题：

- 企业级 Agent 设计是否只等于节点、边和图
- 当前项目是否已经具备企业级客服 Agent 的核心能力
- `workflow`、`trace`、`harness` 三层分别负责什么
- 当前实现的主要缺陷在哪里
- 下一阶段应该如何重构为企业级 P0 Runtime

## 3. 核心结论

### 3.1 当前系统的定位

当前项目已经具备一个可演示的智能客服主链路，覆盖以下能力：

- 多租户与基础鉴权
- 知识库管理与版本发布
- 混合检索
- 基础多 Agent 串联
- 基础 Trace 和日志落库

但从企业级标准看，当前系统更准确的定位是：

**具备企业级方向的 MVP 骨架，而不是已经覆盖大部分真实企业客服场景的成熟 Agent Runtime。**

### 3.2 最重要的判断

当前问题不止是缺少 `harness`。

更核心的问题是：**当前 workflow 仍然是“检索驱动的直线问答流”，还不是“状态驱动 + 决策驱动 + 工具驱动”的企业级 Agent Runtime。**

### 3.3 三个关键结论

1. 企业级 Agent 设计不止是图编排，还包括状态、提示词、工具、决策、风控、观测、评测和运维控制面。
2. 当前仓库已经有 `workflow` 和 `trace`，但几乎没有成型的 `harness` 层。
3. 下一阶段不应该优先继续“加节点”，而应该优先补齐 `tool`、`state`、`decision gate`、`policy`、`evaluation`。

## 4. 企业级 Agent 设计不止图编排

在企业级设计里，`graph` 只是编排视图，只回答“谁先做、谁后做、失败怎么走”。

完整的企业级客服 Agent 至少还包括以下层：

- `Agent Contract`
  - 每个 Agent 的职责边界、输入输出 schema、失败码、动作定义
- `Context Layer`
  - 组装当前问题真正可用的运行时上下文，而不只是原始消息列表
- `State & Memory`
  - 会话状态、结构化事实、槽位、用户上下文、订单上下文
- `Prompt & Policy`
  - 路由 prompt、回答 prompt、风控 prompt、tool 使用规则
- `Tool Layer`
  - 订单、物流、退款、工单、优惠券、发票、CRM 等真实业务能力
- `Decision Layer`
  - `reply / clarify / tool / handoff` 的显式判定
- `Guardrail & Governance`
  - 风险分级、越权控制、引用约束、合规校验
- `Observability`
  - Trace、检索日志、工具日志、成本、时延、失败原因
- `Evaluation`
  - 意图准确率、检索命中率、误答率、转人工率、回归保护
- `Ops & Control Plane`
  - prompt 版本、模型路由、灰度、A/B、成本控制、告警

### 4.1 Context Layer 应显式独立设计

在前面的讨论里，`context` 曾经被隐含在 `memory` 和 `context builder` 里，但从企业级评审视角看，它应该作为独立层显式存在。

`Context Layer` 负责：

- 收集上下文
  - 当前消息
  - 最近多轮对话
  - 当前 session state
  - 已确认事实
  - 用户、订单、售后上下文
- 解析上下文
  - 代词消解
  - 槽位继承
  - 追问承接
  - 话题切换识别
- 压缩上下文
  - 长会话摘要
  - 当前问题相关片段提取
- 输出上下文视图
  - 为 router、decision、tool planner、answer builder 提供统一输入

需要明确区分：

- `memory` 是系统保存了什么
- `context` 是当前这一轮运行时真正拿来推理的工作视图

## 5. `Workflow`、`Trace`、`Harness` 的区别

### 5.1 Workflow

`workflow` 是生产运行链路，回答：

- Agent 怎么执行
- 哪些节点会运行
- 哪一步决定检索、回答、澄清或转人工

### 5.2 Trace

`trace` 是单次执行记录，回答：

- 刚才那一轮问答发生了什么
- 命中了什么知识
- 最终为什么输出这条答案

### 5.3 Harness

`harness` 是测试和评估试验台，回答：

- 如何批量回放很多标准客服场景
- 如何自动判定这次改动有没有提升
- 如何做回归保护
- 如何比较不同 prompt、规则、工具接入方案

### 5.4 三者关系

- `workflow`：让 agent 跑起来
- `trace`：看 agent 跑成什么样
- `harness`：系统化地验证 agent 跑得好不好

## 6. 当前仓库已经具备的基础

### 6.1 已有能力

- 多租户、用户、角色和基础鉴权
- tenant-aware 的知识库与检索
- 聊天、检索、响应、Trace 的日志持久化
- 基于 LangGraph 的基础流程编排
- 前端对话、知识库、Trace 演示页

### 6.2 当前已有但仍较轻量的部分

- 意图识别：目前为关键词规则
- 回答生成：目前为模板式拼接
- 风控：目前为少量敏感词规则
- 检索：可演示，但 embedding 仍是 demo 级实现

### 6.3 当前明显缺少的部分

- 真实业务工具层
- 结构化会话状态层
- 决策网关
- Prompt 注册和版本控制
- Harness 和评测体系
- 模型、策略、成本控制面

## 7. 当前 Agent Workflow 的主要结构性缺陷

以下缺陷比“场景暂未补齐”更关键，因为它们会持续限制系统能力上限。

### 7.1 没有真正的决策层

当前主链路里，只要检索到知识，就会进入回答流程。系统缺少明确的 `decision gate` 来判断：

- 是否该直接回答
- 是否信息不足需要澄清
- 是否应优先调用工具
- 是否必须转人工

这会导致“有命中就答”的稳定误答。

### 7.2 Orchestrator 仍是轻量关键词分类器

当前意图集合过少，且依赖关键词命中，不具备企业级客服常见的：

- 订单查询
- 物流轨迹
- 退款进度
- 发票补开
- 投诉升级
- 多意图混合

也没有意图置信度驱动的分支策略。

### 7.3 流程仍是固定直线流

当前流程更像固定管道：

- orchestrator
- retrieval
- response
- guardrail

缺少以下关键分支：

- `clarify`
- `tool`
- `post-tool decision`
- `handoff task creation`
- `fallback / retry`

### 7.4 多轮上下文没有真正进入 runtime

接口已经定义了 `recent_messages`，但主流程仍然主要只看当前单轮消息。

这意味着：

- 连续追问容易答偏
- 缺少结构化槽位继承
- 无法稳定处理“那这个订单呢”“退款到哪了”这类问题

### 7.5 Response 层仍是模板拼接

当前回答层更像“将 Top1/Top2 结果拼接输出”，而不是：

- 证据约束下的 grounded answer
- 工具结果 + 知识兜底的统一回答
- 缺失信息提示
- 冲突证据处理

### 7.6 Guardrail 过轻且介入过晚

当前 guardrail 更像少量敏感词补丁，而不是完整治理层。缺少：

- 证据一致性校验
- 引用正确性校验
- 越权承诺拦截
- 工具误用拦截
- 隐私和合规策略

### 7.7 Session 有了，但 Conversation State 没有

系统已经持久化消息、检索、响应和 Trace，但没有把以下内容结构化存储为状态：

- 已确认订单号
- 商品名称
- 售后类型
- 退款阶段
- 已补充信息
- 待澄清槽位

### 7.8 Trace 还不够解释决策

当前 Trace 能看过程，但还不够解释：

- 为什么判成这个意图
- 为什么没有走工具
- 为什么选择 reply 而不是 clarify
- 为什么最终 handoff

## 8. Harness 层当前状态

### 8.1 当前已有的测试能力

- 基础单测
- 运行时 Trace
- 检索和回答日志

### 8.2 当前缺失的 Harness 能力

- `scenario harness`
  - 标准客服案例批量回放
- `tool harness`
  - 订单、物流、退款等工具 mock/stub
- `eval harness`
  - 自动比对 intent、action、citation、handoff 是否符合预期
- `prompt harness`
  - 比较不同 prompt 版本效果
- `regression harness`
  - 修改代码后自动回归

### 8.3 结论

当前仓库：

- 有 workflow
- 有 trace
- 有少量基础 tests
- **没有成型 harness**

## 9. 企业级 P0 Runtime 目标形态

下一阶段建议将当前直线流升级为最小企业级 Runtime。

### 9.1 P0 目标流程

- Ingress
- Context Builder
- Router
- Decision Gate
- Tool Planner
- Tool Executor
- Post-Tool Decision
- Retrieval
- Evidence Judge
- Answer Builder
- Clarify Builder
- Handoff Builder
- Guardrail
- Persist Trace / State / Logs

### 9.2 P0 设计原则

- 状态优先于消息
- 决策优先于生成
- 工具优先于静态知识，适用于实时业务查询
- 知识作为规则解释和兜底
- 回答必须可追溯到证据或工具结果

## 10. P0 节点职责建议

### 10.1 Context Builder

职责：

- 合并当前消息、最近消息和已知事实
- 提取结构化槽位
- 标准化查询

### 10.2 Router

职责：

- 识别 intent 和 scenario
- 输出 route candidates 和 intent confidence

### 10.3 Decision Gate

职责：

- 决定下一步是 `reply`、`clarify`、`tool` 还是 `handoff`

这是当前系统最缺的关键节点。

### 10.4 Tool Planner / Tool Executor

职责：

- 为实时业务场景规划工具调用
- 执行订单、物流、退款、工单等工具
- 输出结构化 tool result

### 10.5 Retrieval

职责：

- 在规则说明和知识兜底场景下取证据
- 不负责最终回答决策

### 10.6 Evidence Judge

职责：

- 判断证据是否充分
- 判断证据是否冲突
- 证据不足时不允许进入直接回答

### 10.7 Answer / Clarify / Handoff Builders

职责：

- 将不同分支的结果输出为用户可见响应
- 保留结构化原因，供 Trace 和运营分析使用

### 10.8 Guardrail

职责：

- 审核回答是否脱离证据
- 审核是否越权承诺
- 审核是否存在高风险表达

## 11. P0 State 设计建议

当前 `WorkflowState` 过薄。企业级 P0 至少应扩展为以下字段集合：

- `raw_query`
- `normalized_query`
- `recent_messages`
- `intent`
- `scenario`
- `intent_confidence`
- `conversation_stage`
- `resolved_facts`
- `slots`
- `missing_slots`
- `next_action`
- `decision_reason`
- `tool_calls`
- `tool_results`
- `tool_status`
- `retrieval_hits`
- `retrieval_confidence`
- `evidence_status`
- `draft_answer`
- `answer`
- `citations`
- `confidence`
- `risk_level`
- `risk_tags`
- `handoff_reason`
- `handoff_payload`

### 11.1 P0 最小槽位集合

建议先支持以下槽位：

- `order_id`
- `product_name`
- `refund_id`
- `after_sales_type`
- `phone_suffix`
- `tracking_no`

## 12. P0 优先级建议

### 12.1 P0

- 拆分当前 `agent_workflow` 为多节点 runtime
- 增加 `decision gate`
- 接入 `recent_messages`
- 增加 `tool` 分支
- 为订单、物流、退款、工单接入 mock tool
- 为 Trace 增加 `decision_reason`

### 12.2 P1

- Prompt registry 和版本管理
- Policy / rule 配置化
- 结构化会话状态持久化
- 更完整的 guardrail
- 更完整的客服意图体系

### 12.3 P2

- Harness 体系
- Evaluation 数据集与跑分
- 模型路由和成本控制
- Prompt 灰度和 A/B

## 13. 建议的目录演进

建议将后端逐步收敛为如下结构：

```text
server/app/services/agents/
  runtime.py
  state.py
  context_builder.py
  router.py
  decision.py
  tool_planner.py
  tool_executor.py
  retrieval.py
  evidence.py
  answer.py
  clarify.py
  handoff.py
  guardrail.py

server/app/prompts/
  registry.py
  renderer.py
  templates/

server/app/policies/
  rules.py
  escalation.py
  tool_policy.py

server/app/evaluation/
  datasets.py
  runner.py
  metrics.py
```

## 14. 建议的 Harness 目录形态

后续建议引入如下结构：

```text
server/tests/harness/
  scenarios/
    order_tracking.yaml
    refund_policy.yaml
    after_sales_handoff.yaml
  tool_mocks.py
  test_chat_harness.py
```

Harness 的核心任务不是替代 workflow，而是：

- 批量回放场景
- 固定上下文和工具返回
- 自动判分
- 防止回归

## 15. Runtime Framework Spec

这一层用于回答：企业级客服 Agent 的运行时框架到底应该由什么组成。

### 15.1 Runtime 分层

建议至少包含以下模块：

- `Ingress`
  - 规范化请求、装载租户和会话信息
- `Context Layer`
  - 组装本轮有效上下文
- `State & Memory`
  - 读取和回写结构化会话状态
- `Routing Layer`
  - 输出 intent、scenario、route candidates
- `Decision Layer`
  - 决定 `reply / clarify / tool / handoff`
- `Tool Layer`
  - 负责业务工具规划和执行
- `Retrieval Layer`
  - 负责知识证据召回
- `Evidence Layer`
  - 负责证据充分性判断
- `Answer Layer`
  - 负责 grounded answer 生成
- `Guardrail Layer`
  - 负责最终风控和放行
- `Persistence Layer`
  - 负责会话、trace、state、tool log 落库

### 15.2 Runtime 基础控制能力

除了节点职责本身，Runtime 还应具备：

- timeout
- retry
- fallback
- graceful degradation
- tool failure isolation
- prompt/version routing
- model routing
- cost budget
- rate limit

### 15.3 Runtime Contract 要求

每个 Agent 或 Node 都建议统一具备：

- 输入 schema
- 输出 schema
- 错误类型
- 状态更新范围
- 可观测字段
- 决策原因输出

## 16. Agent Loop Spec

这一层用于回答：Agent Runtime 不只是有哪些节点，而是这些节点如何在一次运行中反复迭代直到收敛。

### 16.1 为什么要单独设计 Loop

如果只定义 workflow 节点和边，而不单独定义 loop，系统通常会出现以下问题：

- tool 调完后不知道该回到哪里
- 证据不足时不知道该重检索还是澄清
- 澄清后缺少恢复执行点
- 多轮场景中容易反复误判
- 没有最大迭代次数，容易进入死循环

因此，企业级 Runtime 需要把 `loop` 当成独立设计对象，而不是隐含在图编排里。

### 16.2 P0 Loop 目标

P0 阶段建议实现“有界收敛 loop”，即：

- 支持有限次内部迭代
- 每轮迭代都有明确状态更新
- 明确何时继续、何时结束
- 明确何时等待用户输入下一轮

### 16.3 Loop 基本流程

一次 Agent 运行可以抽象为：

1. build context
2. route scenario
3. make decision
4. execute branch
5. update state
6. evaluate continuation
7. terminate or continue

### 16.4 P0 Loop 分支行为

#### 情况 A：直接回答

- route 后 decision 认为证据充分
- 进入 retrieval 或直接使用已有 tool result
- answer builder 生成草稿
- guardrail 放行
- persist state
- terminate

#### 情况 B：需要调 tool

- decision 输出 `tool`
- tool planner 生成 tool calls
- tool executor 执行
- tool result 写回 state
- loop 回到 decision

这一点非常关键：  
**tool 之后不应直接生成最终答案，而应重新进入 decision，判断是继续答、继续澄清还是转人工。**

#### 情况 C：需要澄清

- decision 输出 `clarify`
- clarify builder 生成问题
- persist 当前 state
- terminate，并等待用户下一轮输入

这里的 terminate 是“当前运行结束”，不是“整个会话结束”。

#### 情况 D：需要转人工

- decision 或 guardrail 输出 `handoff`
- handoff builder 生成交接摘要
- persist state 和 handoff payload
- terminate

### 16.5 Loop State Mutation 规则

每次 loop 只能更新本轮负责的状态字段，避免节点互相污染。

建议约束如下：

- `context builder`
  - 更新 `normalized_query`、`recent_messages`、`resolved_facts`、`slots`
- `router`
  - 更新 `intent`、`scenario`、`intent_confidence`
- `decision`
  - 更新 `next_action`、`decision_reason`、`missing_slots`
- `tool planner`
  - 更新 `tool_calls`
- `tool executor`
  - 更新 `tool_results`、`tool_status`
- `retrieval`
  - 更新 `retrieval_hits`、`retrieval_confidence`
- `evidence judge`
  - 更新 `evidence_status`
- `answer / clarify / handoff builders`
  - 更新 `draft_answer`、`answer`、`handoff_payload`
- `guardrail`
  - 更新 `risk_level`、`risk_tags`、`final_action`

### 16.6 Loop Continuation Condition

建议显式定义继续条件：

- tool 执行完成，且结果还需要进一步决策
- retrieval 结果不足，且允许一次 query rewrite 或 reroute
- evidence 冲突，需要切换到 clarify 或 handoff 之前做最后一次判断

建议显式定义不继续条件：

- 已产出最终 `reply`
- 已进入 `clarify`
- 已进入 `handoff`
- 已达到最大迭代次数
- 发生不可恢复错误

### 16.7 Max Iteration 与防死循环

企业级 Runtime 必须有迭代上限。

P0 建议：

- 每次请求最大内部 loop 次数：`3`
- 单次 tool retry 次数：`1`
- 单次 retrieval rewrite 次数：`1`

超过上限时，默认降级为：

- `clarify`，如果缺信息
- `handoff`，如果高风险或工具失败

### 16.8 Tool / Retrieval Retry Policy

P0 建议采用最简单可控策略：

- tool timeout：直接记录失败，不无限重试
- tool empty result：交给 decision 判断是澄清还是 handoff
- retrieval low confidence：允许一次 query rewrite
- retrieval no hit：优先澄清，不强答

### 16.9 Clarify 恢复机制

`clarify` 不是失败，而是 loop 的一种合法终态。

下一轮用户补充信息后，应：

- 读取上一轮 `conversation_state`
- 合并用户新增槽位
- 恢复 route 和 decision
- 不丢失上一轮已确认事实

这意味着：

- clarify 需要持久化 `missing_slots`
- context builder 需要识别“这是澄清回复”

### 16.10 Handoff 恢复机制

进入 `handoff` 后，当前自动化 loop 终止。

后续如果人工处理完成并回写结果，系统应支持：

- 更新 session state
- 记录人工结论
- 作为后续长期 memory 的一部分

### 16.11 P0 Loop 伪代码

```python
for iteration in range(MAX_LOOP_COUNT):
    build_context(state)
    route(state)
    decide(state)

    if state.next_action == "tool":
        plan_tools(state)
        execute_tools(state)
        continue

    if state.next_action == "clarify":
        build_clarify_answer(state)
        persist(state)
        break

    if state.next_action == "handoff":
        build_handoff_payload(state)
        persist(state)
        break

    retrieve_evidence(state)
    judge_evidence(state)

    if state.evidence_status != "sufficient":
        build_clarify_answer(state)
        persist(state)
        break

    build_answer(state)
    guardrail(state)

    if state.final_action in ("clarify", "handoff"):
        persist(state)
        break

    persist(state)
    break
```

### 16.12 Loop 设计结论

企业级 Agent Runtime 中：

- `workflow` 解决有哪些节点
- `loop` 解决节点如何迭代到收敛

两者缺一不可。

## 17. Harness Framework Spec

这一层用于回答：如何系统化验证 Runtime 的好坏，而不是靠手工点点点试用。

### 16.1 Harness 目标

- 批量回放标准客服场景
- 固定 tool mock 和上下文输入
- 自动判断结果是否符合预期
- 输出回归报告
- 比较不同 prompt、规则、模型和工具方案

### 16.2 Harness 组成

- `Scenario Dataset`
  - 标准 case 集合
- `Runner`
  - 批量运行 workflow 或 API
- `Tool Mock Layer`
  - 固定订单、物流、退款等返回
- `Judge Layer`
  - rule-based judge
  - llm-based judge
  - mixed judge
- `Metrics Layer`
  - 统计准确率、误答率、handoff 率等指标
- `Regression Reporter`
  - 比较不同版本结果差异

### 16.3 建议的 Case 结构

每个场景至少应包含：

- `name`
- `message`
- `recent_messages`
- `conversation_state`
- `mock_tools`
- `expected_intent`
- `expected_action`
- `required_citations`
- `forbidden_titles`
- `expected_risk_level`

### 16.4 Harness 最小评测指标

- intent accuracy
- action accuracy
- citation correctness
- clarification recall
- handoff precision
- tool success rate
- regression failure count

## 18. Agent Example Spec

这一层用于回答：不仅要有抽象架构，还要有可复用、可评审的 Agent 示例模板。

### 17.1 Router Agent

职责：

- 识别当前问题属于什么业务场景
- 输出 intent、scenario、confidence

输入：

- 当前消息
- recent messages
- conversation state

输出：

- `intent`
- `scenario`
- `intent_confidence`

失败样例：

- 把订单查询误判为售后 SOP
- 把退款进度误判为退款政策

### 17.2 Decision Agent

职责：

- 决定下一步是答复、澄清、调用工具还是转人工

输入：

- intent
- scenario
- slots
- missing_slots
- risk hints

输出：

- `next_action`
- `decision_reason`

失败样例：

- 应该澄清却直接回答
- 应该调物流工具却直接走知识库

### 17.3 Tool Planning Agent

职责：

- 规划 tool 调用和参数补全策略

输入：

- scenario
- slots
- conversation state

输出：

- `tool_calls`
- `tool_reason`

失败样例：

- 工具参数不全仍然执行
- 同一场景误选错误工具

### 17.4 Answer Agent

职责：

- 基于证据或工具结果生成 grounded answer

输入：

- tool results
- retrieval hits
- evidence status

输出：

- `draft_answer`
- `citations`
- `confidence`

失败样例：

- 引用错知识
- 工具结果和回答不一致

### 17.5 Guardrail Agent

职责：

- 审核最终回答是否可放行

输入：

- draft answer
- citations
- tool results
- risk hints

输出：

- `answer`
- `risk_level`
- `risk_tags`
- `final_action`

失败样例：

- 越权承诺未被拦截
- 高风险投诉场景未转人工

## 19. 还有哪些容易被遗漏

除了前面已经讨论的 workflow、context、memory、harness 和 runtime，企业级评审还常漏掉以下内容：

- `Tool Contract`
  - 工具权限、参数校验、幂等性、失败回写
- `Human-in-the-loop`
  - handoff 后给人工什么摘要，人工结果如何回写 state
- `Knowledge Governance`
  - 哪些知识可直接回答，哪些只能辅助参考
- `Failure Taxonomy`
  - 误路由、误检索、误答、漏澄清、漏转人工、tool 失败
- `Data Flywheel`
  - bad case 沉淀、反馈回收、知识优化、prompt 优化

## 20. 最终总结

### 20.1 当前项目的真实状态

当前项目已经具备：

- 企业级方向正确的整体架构
- 可演示的主链路
- 多租户、知识库、Trace、日志等较好的底座

但还不具备：

- 大部分企业客服真实场景的闭环处理能力
- 工具驱动的业务处理能力
- 状态驱动的多轮推理能力
- 可持续迭代的 Harness 和 Evaluation 能力

### 20.2 当前最关键的升级方向

不是继续增加更多静态节点，而是把系统升级为：

**状态驱动 + 决策驱动 + 工具驱动 + 可评测驱动**

### 20.3 一句话结论

当前系统已经是一个不错的企业级客服 Agent 原型，但下一阶段的重点应该从“把图画完整”转向“把 runtime 做对”。
