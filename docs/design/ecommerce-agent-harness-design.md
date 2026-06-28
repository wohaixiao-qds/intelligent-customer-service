# 电商客服 Agent Harness 设计方案
# E-commerce Customer Service Agent Harness Design

## 1. 文档信息 / Document Info

- 文档名称：电商客服 Agent Harness 设计方案
- 版本：v1.0
- 状态：设计稿
- 更新时间：2026-06-26
- 适用范围：当前仓库 `intelligent-customer-service`

## 2. 设计目标 / Design Goals

本文档用于把当前 `agent` 环节重新定义为 `harness`（测试试验台 / Test Harness）约束下的运行体系，重点回答：

- 当前 `agent` 不应只被看成一个 LLM 调用链，而应被看成可回放、可判分、可回归的运行系统
- `workflow`、`trace`、`harness` 三层分别怎么分工
- 当前 `runtime` 应如何按 `harness` 的规范组织 / How runtime should be organized under harness rules
- 售后场景如何作为首批标准场景接入 `harness` / How after-sales scenarios enter harness first

## 3. 术语对照 / Terminology

| 中文 | English | 说明 |
| --- | --- | --- |
| 工作流 | `workflow` | 在线执行链路，负责真正把请求跑起来 / Online execution flow |
| 运行轨迹 | `trace` | 记录一次运行中每个节点做了什么 / Execution trace |
| 测试试验台 | `harness` | 批量回放、自动判分、回归验证的控制面 / Test control plane |
| 运行时 | `runtime` | Agent 在线执行的程序主体 / Runtime engine |
| 场景 | `scenario` | 一类固定业务问题，如售后申请、投诉升级 / Business scenario |
| 用例 | `case` | 一条可执行的标准测试样本 / Test case |
| 回放 | `replay` | 把历史问题按固定输入重新跑一遍 / Replay |
| 期望值 | `expectation` | 这条 case 预期应该得到什么结果 / Expected result |
| 判分器 | `judge` | 自动比较实际结果和期望结果 / Automatic judge |
| 决策 | `decision` | 判断下一步是回答、澄清、调用工具还是转人工 / Next-step decision |
| 工具 | `tool` | 订单、物流、退款、工单等业务能力 / Business tool |
| 兜底规则 | `guardrail` | 风险控制和最终放行机制 / Safety guardrail |
| 引用 | `citation` | 回答所依据的知识证据 / Citation |
| 转人工 | `handoff` | 把问题交给人工客服继续处理 / Human handoff |
| 状态快照 | `state snapshot` | 一次运行结束后的结构化会话状态 / Structured state after a run |

## 4. 核心结论 / Key Conclusions

### 4.1 Agent 不是单个模型，而是受控运行面 / Agent is a controlled execution surface

当前项目里的 `agent` 更适合定义为：

`request -> context -> routing -> decision -> tool/retrieval -> answer -> guardrail -> trace`

其中：

- `workflow` 负责在线执行
- `trace` 负责记录过程
- `harness` 负责批量验证、回放和回归

因此，`agent` 的正确设计不是“多写一个 prompt”，而是“把运行链路变成可测试、可回放、可评测的标准化执行面”。

### 4.2 Harness 是 agent 的控制平面 / Harness is the control plane for agent

`harness` 不直接面向真实用户，而是负责：

- 固定输入
- 固定上下文
- 固定工具返回
- 固定期望结果
- 批量执行并判分

它的目标不是“让回答更像人”，而是“让每次改动都能验证是否变好”。

### 4.3 当前项目最适合先按售后场景落地 / Best to start with after-sales

当前仓库已经有：

- 基础 runtime
- 基础 trace
- 基础 harness 目录
- 售后场景文档与首批 eval 数据

因此，最合适的做法是先把售后场景变成 harness 的标准样板，再反推整个 agent 设计。

### 4.4 连贯性不是“多带几条 history”，而是显式上下文工程 / Continuity needs explicit context engineering

当前项目已经有 `recent_messages + conversation_state + conversation_summary`，但这还只是“把历史带进来”。

若要让用户感知到“这个客服在连续处理同一件事”，还需要补一层显式连续性结构：

- `task_card`
  - 表示当前正在处理的任务卡片，如“售后申请补槽位中 / 查询售后进度中”
- `route_inertia`
  - 当用户只是补充信息或继续追问时，优先沿用当前任务，不把每一轮都当成全新问题
- `memory_recall`
  - 支持“我刚才的订单号是多少 / 你刚才让我补什么信息”这类短期会话记忆回查
- `continuity_trace`
  - trace 和 state snapshot 中应显式记录本轮是“新任务 / 延续任务 / 记忆回查”

因此，本项目里“上下文工程 / Context Engineering”的第一优先级，不是继续扩大 prompt，而是把这 4 个连续性能力补齐。

## 5. 当前实现与 Harness 的对应关系 / Mapping Between Current Runtime and Harness

当前 runtime 已经具备一个可被 harness 驱动的结构：

- `context`
- `router`
- `route_check`
- `decision`
- `tool_planner`
- `tool_executor`
- `retrieval`
- `evidence`
- `answer_check`
- `response`
- `guardrail`

这条链路在工程上已经足够接近 harness 的执行对象，只是还需要把契约补齐。

### 4.1 当前文件映射

- [`server/app/services/agents/runtime.py`](</Users/zhangyu/CodeDevelopment/intelligent-customer-service/server/app/services/agents/runtime.py>)
  - runtime 编排入口
- [`server/app/services/agents/state.py`](</Users/zhangyu/CodeDevelopment/intelligent-customer-service/server/app/services/agents/state.py>)
  - 统一 state contract
- [`server/tests/harness/schema.py`](</Users/zhangyu/CodeDevelopment/intelligent-customer-service/server/tests/harness/schema.py>)
  - harness case schema
- [`server/tests/harness/runner.py`](</Users/zhangyu/CodeDevelopment/intelligent-customer-service/server/tests/harness/runner.py>)
  - case 执行器
- [`server/tests/harness/judge.py`](</Users/zhangyu/CodeDevelopment/intelligent-customer-service/server/tests/harness/judge.py>)
  - 规则判分器

## 6. Harness 规范下的 Agent 分层 / Agent Layers Under Harness Rules

### 6.1 Runtime 层 (Runtime Layer)

Runtime 层只负责“跑”：

- 读取请求和会话状态
- 装配上下文
- 执行路由、决策、检索、工具、回答、风控
- 产出响应与 trace

Runtime 不负责：

- 评测
- case 管理
- 批量回放
- 版本对比

### 6.2 Harness 层 (Harness Layer)

Harness 层只负责“测”：

- 定义标准场景
- 固定 mock 输入
- 固定期望输出
- 执行 batch 回归
- 对比版本差异

Harness 不直接承载业务逻辑，但它决定业务逻辑是否可验证。

### 6.3 Trace 层 (Trace Layer)

Trace 层只负责“记”：

- 每个节点输入摘要
- 每个节点输出摘要
- 节点耗时
- 决策原因
- 工具调用结果
- 风险与兜底原因

Trace 不是判分器，但它是 harness 的主要可观测输入。

## 7. Harness 需要的 Agent Contract / Required Agent Contracts

### 7.1 统一输入 (Unified Input)

每个场景 case 最少应包含：

- `message`
- `recent_messages`
- `persisted_state`
- `mock_retrieval_hits`
- `mock_tool_results`

### 7.2 统一输出 (Unified Output)

每次运行至少应产出：

- `intent`
- `scenario`
- `decision_reason`
- `tool_calls`
- `tool_results`
- `retrieval_hits`
- `answer`
- `action`
- `risk_level`
- `citations`
- `handoff_reason`
- `state_snapshot`
- `task_card`
- `continuity_mode`

### 7.3 统一失败语义 (Unified Failure Semantics)

失败不能只表现为“没答对”，而应结构化表达为：

- 路由失败
- 槽位缺失
- 工具失败
- 检索不足
- 回答不对齐
- 风险拦截
- 转人工兜底

## 8. Harness Case 规范 / Harness Case Spec

### 8.1 Scenario Case / 标准单轮场景用例

用于单轮标准场景验证。

建议字段：

- `name`
- `message`
- `recent_messages`
- `persisted_state`
- `retrieval_hits`
- `tool_results`
- `expectations`

### 8.2 Replay Case / 历史回放用例

用于多轮 bad case 回放。

建议字段：

- `name`
- `source`
- `issue_type`
- `initial_recent_messages`
- `initial_persisted_state`
- `turns`

### 8.3 Expectation Case / 期望结果定义

建议统一判分维度：

- `action`
- `intent`
- `scenario`
- `tool_names`
- `required_citations`
- `forbidden_citations`
- `answer_contains`
- `risk_level`

当前 `server/tests/harness/schema.py` 和 `judge.py` 已经基本具备这个结构。

## 9. Agent 运行时规范 / Runtime Spec

### 9.1 连续性层 / Continuity Layer

在当前 `context -> router -> decision -> response` 之间，运行时应长期维持一个轻量连续性模型：

```text
session
  -> recent_messages
  -> resolved_facts
  -> task_card
  -> route_inertia
  -> memory_recall
```

推荐职责如下：

- `context_builder`
  - 合并最近消息、结构化状态、已确认 facts
  - 生成或刷新 `task_card`
- `router`
  - 先判断是否属于 `memory_recall`
  - 再判断是否应走 `route_inertia`
  - 最后再进入正常 domain routing
- `response`
  - 对 `memory_recall` 直接结构化回答
  - 对 `route_inertia` 明确体现“接着上一轮继续处理”

### 9.2 Task Card 最小规范 / Minimal Task Card Spec

`task_card` 首期建议最少包含：

- `domain`
- `scenario`
- `status`
- `known_facts`
- `missing_slots`
- `continuity_mode`

示例：

```json
{
  "domain": "after_sales",
  "scenario": "after_sales_apply",
  "status": "collecting_slots",
  "known_facts": {
    "order_id": "A123456",
    "after_sales_type": "换货"
  },
  "missing_slots": ["issue_description"],
  "continuity_mode": "task_continue"
}
```

### 9.3 Memory Recall 首期范围 / Memory Recall Scope v1

首期不做开放式“自由回忆聊天记录”，只做业务强相关的短期记忆回查：

- 回查订单号
- 回查退款单号
- 回查售后单号
- 回查已确认的售后类型
- 回查当前仍缺哪些槽位
- 回查当前正在处理什么任务

这样可以保证：

- 不依赖 LLM 自由生成记忆
- 不额外放大 hallucination 风险
- 可直接纳入 harness 回归

### 9.1 运行顺序 (Execution Order)

建议标准化为：

1. `context`
2. `router`
3. `route_check`
4. `decision`
5. `tool_planner` 或 `retrieval`
6. `tool_executor`
7. `evidence`
8. `answer_check`
9. `response`
10. `guardrail`

### 9.2 决策边界 (Decision Boundary)

每轮必须显式回答以下问题：

- 这是哪个意图
- 应该先回答还是先澄清
- 是否需要工具
- 是否需要检索证据
- 是否必须转人工

### 9.3 状态边界 (State Boundary)

Runtime 的状态必须可持久化并可回放，至少包括：

- `resolved_facts`
- `slots`
- `missing_slots`
- `intent`
- `scenario`
- `tool_calls`
- `tool_results`
- `risk_tags`
- `handoff_payload`

## 10. Harness 判分规则 / Scoring Rules

### 10.1 规则判分优先 (Rule-based First)

首期建议采用规则判分，因为它：

- 稳定
- 可解释
- 易回归
- 不依赖额外 LLM 成本

### 10.2 判分维度 (Scoring Dimensions)

最少包含：

- `intent accuracy`
- `scenario accuracy`
- `action accuracy`
- `tool correctness`
- `citation correctness`
- `risk correctness`
- `handoff correctness`

### 10.3 何时需要 LLM Judge / When to use LLM Judge

只有当以下问题无法靠规则稳定判断时，再引入 LLM Judge：

- 回答是否“语义上等价”
- 多句改写是否保留关键信息
- 总结类输出是否覆盖全部要点

也就是说，`LLM` 适合做辅助判分，不适合做唯一真值。

## 11. 售后场景如何接入 Harness / After-sales Integration

### 11.1 首批建议只做售后样板 / Start with after-sales as the template

建议先把售后场景作为 harness 的首批标准域，原因是：

- 场景边界清晰
- 知识型、澄清型、转人工型都能覆盖
- 很适合做回归基线

### 11.2 售后 harness 的最小覆盖 / Minimum coverage for after-sales harness

首批应至少覆盖：

- `after_sales_rule`
- `after_sales_process`
- `after_sales_apply`
- `after_sales_complaint`
- `after_sales_progress`

### 11.3 售后 harness 的关键能力 / Key capabilities

- 知识问题能走到检索
- 缺槽位问题能触发澄清
- 投诉问题能稳定转人工
- 进度问题能走 tool 或 mock tool
- 结果可在 trace 中复盘

## 12. 推荐目录形态 / Recommended Directory Layout

建议后续保持如下结构：

```text
server/tests/harness/
  schema.py
  runner.py
  judge.py
  scenarios/
  replays/
  reports/
```

对应业务文档建议保持：

```text
docs/after-sales/
  after-sales-coverage-plan.md
  after-sales-scenario-taxonomy.md
  after-sales-utterance-grammar.md
  after-sales-eval-first-batch.md
  after-sales-eval-first-batch.json
  after-sales-page-test-guide.md
```

## 13. 当前项目的设计建议 / Design Recommendations

### 13.1 不要把 Agent 继续理解成“一个 prompt” / Do not treat agent as a single prompt

当前项目后续的正确方向是：

- `agent` = 可执行 runtime
- `harness` = 可验证控制面
- `LLM` = 其中一个可替换能力层

### 13.2 不要把售后做成独立平行系统 / Do not build a parallel after-sales system

售后应该接入现有主链路，而不是另起一套系统：

- 复用现有 `runtime`
- 复用现有 `state`
- 复用现有 `trace`
- 复用现有 `harness`

### 13.3 先做售后样板，再扩全域客服 / Start with after-sales, then expand

建议顺序：

1. 售后场景标准化
2. 售后 harness 跑通
3. 售后回归集稳定
4. 再扩展到订单、物流、退款、投诉等全域场景

## 14. 当前项目落地设计 / Concrete Design for This Project

如果把前面的讨论收敛成可执行方案，当前项目建议先按“一个场景域、一个 skill、一个 prompt 组、一组 tool、一个 harness”来落。

### 14.1 第一阶段只做一个售后 skill / Start with one after-sales skill

不要先拆成很多 skill。当前最合适的做法是：

- 先做 `after_sales_skill`
- 再把售后内部的 `rule / process / apply / complaint / progress / exception` 作为子场景
- 先让这一个 skill 跑通，再扩展其他域

这样做的好处是：

- 结构清楚
- 改动集中
- harness 好测
- 不会过早把系统拆碎

### 14.2 售后 skill 的内部结构 / Internal Structure of After-sales Skill

建议这个 skill 内部固定成五块：

1. `prompt`
   - 负责识别意图、抽槽位、做决策、生成回答
2. `context`
   - 负责把最近消息、会话状态、知识证据装进当前轮
3. `tool`
   - 负责查售后单、查进度、建工单、查规则来源
4. `policy`
   - 负责高风险、缺槽位、转人工、超时兜底
5. `harness`
   - 负责用标准 case 测这套组合是否稳定

### 14.3 prompt 要拆成四类 / Prompt Split

不要只用一个大 prompt，建议拆成下面几类：

- `intent_router_prompt`
  - 判断是不是售后，以及属于哪个子场景
- `slot_extract_prompt`
  - 抽取 `order_id`、`case_id`、`after_sales_type`、`issue_desc`
- `decision_prompt`
  - 判断下一步是 `reply / clarify / tool / handoff`
- `answer_prompt`
  - 基于知识或工具结果生成最终回答
- `handoff_prompt`
  - 生成转人工摘要，给人工客服接手

### 14.4 tool 要先注册再调用 / Tool Registry First

建议最少先准备这几类工具：

- `query_after_sales_case`
- `create_after_sales_ticket`
- `query_after_sales_progress`
- `query_after_sales_policy`

工具层必须统一协议：

- `tool_name`
- `arguments`
- `timeout_ms`
- `fallback_action`
- `result schema`

### 14.5 代码里只保留硬规则 / Keep Only Hard Rules in Code

代码不应该继续承载大量场景判断，只保留硬边界：

- 投诉升级必须可转人工
- 关键槽位缺失必须澄清
- 工具超时必须兜底
- 高风险内容必须拦截
- 合规或越权必须拒绝

### 14.6 harness 怎么测 / How Harness Should Test

`harness` 不测“模型像不像人”，只测下面这些：

- 场景识别对不对
- 子场景路由对不对
- 是否该澄清时真的澄清了
- 是否该调工具时真的调了
- 是否该转人工时真的转了
- 答案有没有引用对的证据

### 14.7 当前项目的执行顺序 / Execution Order

推荐按这个顺序推进：

1. 固定 `after_sales_skill`
2. 拆出 `prompt registry`
3. 注册 `tool registry`
4. 收口 `policy / guardrail`
5. 用 `harness` 补首批售后 case
6. 跑回归，修 prompt 和规则
7. 再扩别的业务域

### 14.8 六个关键能力的落地方式 / Six Core Capabilities

下面这 6 个概念不是口号，应该分别落到机制、任务和指标上。

#### 1. 上下文工程 / Context Engineering

- 机制：
  - `context builder`
  - 最近消息窗口
  - `conversation_state`
  - `conversation_summary`
  - 检索证据拼装
- 对应任务：
  - `R003`
  - `R004`
  - `R005`
  - `R031`
  - `R041`
- 验收指标：
  - 上下文是否能稳定继承槽位
  - 长会话是否会被压缩而不失真
  - 当前轮是否只带相关信息进入推理

#### 2. Agent 专业化 / Agent Specialization

- 机制：
  - `after_sales_skill`
  - `prompt registry`
  - `tool registry`
  - `skill registry`
- 对应任务：
  - `R036`
  - `R037`
  - `R038`
  - `R041`
- 验收指标：
  - 售后是否只走一个 skill 入口
  - prompt / tool 是否能按技能域独立替换
  - 新增业务域时是否不需要重写主流程

#### 3. 持久化记忆 / Persistent Memory

- 机制：
  - `conversation_state`
  - `conversation_summary`
  - `tool_call_log`
  - `trace`
- 对应任务：
  - `R004`
  - `R016`
  - `R017`
  - `R031`
- 验收指标：
  - 是否能跨轮继承订单号、售后单号等关键信息
  - 是否能恢复前一轮的决策状态
  - 历史坏 case 是否能复现

#### 4. 架构约束 / Architectural Constraints

- 机制：
  - `runtime / skill / prompt / tool / harness` 分层
  - `policy / guardrail`
  - 统一 contract
  - 结构化输出
- 对应任务：
  - `R001`
  - `R002`
  - `R007`
  - `R008`
  - `R014`
  - `R021`
  - `R039`
- 验收指标：
  - 是否还能把业务逻辑写回到 runtime 里
  - 是否所有关键输出都可结构化
  - 是否高风险边界有硬约束

#### 5. 反馈循环 / Feedback Loop

- 机制：
  - `harness`
  - `judge`
  - `replay`
  - prompt versioning
  - 指标面板
- 对应任务：
  - `R022`
  - `R023`
  - `R024`
  - `R032`
  - `R033`
  - `R043`
  - `R046`
- 验收指标：
  - prompt 改动后是否能批量回归
  - bad case 是否能被 replay
  - 是否能量化识别/回答/转人工的变化

#### 6. 熵管理 / Entropy Management

- 机制：
  - 置信度阈值
  - `clarify`
  - `handoff`
  - 上下文压缩
  - tool fallback
  - 结构化输出约束
- 对应任务：
  - `R007`
  - `R012`
  - `R014`
  - `R030`
  - `R031`
  - `R039`
  - `R044`
- 验收指标：
  - 是否减少无效分支和自由发挥
  - 是否在低置信度时主动澄清
  - 是否在工具失败时快速收敛到兜底路径

## 15. Claude 对照 / Claude Mapping

Claude 公开出来的设计思路，可以和当前项目直接对齐为：

```mermaid
flowchart LR
    A["Claude 公开设计"] --> B["System Prompt"]
    A --> C["Context Engineering"]
    A --> D["Tool Use"]
    A --> E["Agent Skills"]
    A --> F["Harness / Evals"]

    B --> B1["你项目里的 prompt / policy"]
    C --> C1["context builder / memory / retrieval"]
    D --> D1["tool registry / tool contract"]
    E --> E1["skill registry / after_sales skill"]
    F --> F1["harness / judge / replay"]
```

对应关系：

- `System Prompt` -> 你们的 `prompt registry + policy`
- `Context Engineering` -> 你们的 `context builder + memory + retrieval`
- `Tool Use` -> 你们的 `tool registry + tool contract`
- `Agent Skills` -> 你们的 `skill registry + after_sales skill`
- `Harness / Evals` -> 你们的 `harness + judge + replay`

这个映射的意义是：

- `prompt` 负责策略
- `context` 负责装载运行信息
- `tool` 负责执行真实动作
- `skill` 负责封装业务域
- `harness` 负责验证效果
- `runtime` 负责把这些串起来跑

## 16. 结论 / Conclusion

当前项目的 `agent` 环节，应该按 `harness` 规范来设计成一个“可执行、可回放、可判分、可回归”的 runtime 体系。

最合适的落地方式不是先堆更多 prompt，而是先把：

- `scenario`
- `state`
- `decision`
- `tool`
- `trace`
- `judge`

这六件事标准化。

这样后续无论是售后、退款、物流还是投诉，都能复用同一套 harness 规范。
