# 电商客服 Conversation Shell 设计方案
# E-commerce Customer Service Conversation Shell Design

## 1. 文档信息 / Document Info

- 文档名称：电商客服 Conversation Shell 设计方案
- 版本：v1.0
- 状态：设计稿
- 更新时间：2026-06-27
- 适用范围：当前仓库 `intelligent-customer-service`
- 关联文档：
  - [ecommerce-agent-harness-design.md](ecommerce-agent-harness-design.md)

## 2. 背景问题 / Problem Statement

当前项目已经具备：

- `recent_messages`
- `conversation_state`
- `conversation_summary`
- `task_card`
- `memory_recall`

但用户仍会感知“不像人在聊天”，主要不是因为模型不够强，而是因为系统目前更擅长：

- 抽槽位
- 路由到业务场景
- 调工具或检索

却还不够擅长：

- 像人一样接话
- 先确认目的，再执行动作
- 先说明身份和边界，再继续服务
- 在越界请求、闲聊、补充实体、追问步骤之间切换自然

因此，本设计提出在 `skill runtime` 之上增加一层 `Conversation Shell`。

## 3. 设计目标 / Design Goals

`Conversation Shell` 的目标不是替代售后 skill，而是让客服先像一个“会说话、会接话、会确认”的服务入口。

它重点解决 5 类问题：

1. `identity`
中文：用户问“你是智能客服吗”
English: identity / role clarification

2. `boundary`
中文：用户提出越界诉求，如“帮我订外卖”
English: scope boundary / out-of-domain handling

3. `intent_clarify`
中文：用户只发一个实体，如“订单号 A12345”
English: intent confirmation before execution

4. `task_continue`
中文：用户说“然后呢 / 下一步呢 / 我刚才的订单号是多少”
English: conversational continuity and short-term memory

5. `business_execute`
中文：在意图明确后，再进入业务 skill
English: hand off to business domain execution

## 4. 从“流程机”到“像人”的核心差异 / Why Human-like Feels Different

### 4.1 当前项目更像流程机 / Current Runtime Feels Procedural

当前主链路偏向：

`message -> slot extraction -> routing -> decision -> tool/retrieval -> answer`

优点：

- 业务执行明确
- 工程上可控
- 易于回归

缺点：

- 容易把“用户补充了一个实体”直接理解为“允许立即执行”
- 容易把“闲聊、身份确认、边界探测”错误吸进业务 skill
- 回复虽正确，但不够自然

### 4.2 人类式客服先判断“这轮该怎么接话” / Human-like Support First Decides How to Respond

更自然的顺序应是：

`message -> conversation shell -> business runtime`

其中 `conversation shell` 先判断本轮动作类型：

- 先自我介绍
- 先说明边界
- 先确认用户想查物流还是退款还是售后
- 先延续上轮任务
- 或者才真正进入业务执行

## 5. Conversation Shell 定义 / What Conversation Shell Is

`Conversation Shell` 是一个位于业务 runtime 之前的轻量对话管理层。

它负责：

- 角色表达 / Role expression
- 能力边界表达 / Capability boundary
- 意图确认 / Intent clarification
- 对话动作选择 / Turn action selection
- 任务延续 / Task continuation

它不负责：

- 实际工具执行
- 领域知识检索
- 售后规则本体判断

## 6. 目标架构 / Target Architecture

```mermaid
flowchart LR
    A["User Message"] --> B["Conversation Shell"]
    B --> C["Identity Response"]
    B --> D["Boundary Response"]
    B --> E["Intent Clarify"]
    B --> F["Task Continue"]
    B --> G["Business Execute"]
    G --> H["After-sales Skill / Other Skills"]
    H --> I["Tool / Retrieval / Policy"]
    I --> J["Answer"]
    J --> K["Trace / Harness"]
```

## 7. Shell 的五类动作 / Five Shell Actions

### 7.1 `identity`

适用输入：

- `你是智能客服吗`
- `你是机器人吗`
- `你能做什么`

目标：

- 明确身份
- 给出能力范围
- 保持友好和服务感

示例回复：

`我是智能客服助手，可以帮你处理平台内的商品、订单、售后等相关问题。`

### 7.2 `boundary`

适用输入：

- `帮我订外卖`
- `帮我叫车`
- `帮我写论文`

目标：

- 礼貌拒绝越界能力
- 不直接结束会话
- 引导回平台内可处理事务

示例回复：

`目前我只能帮助处理平台内商品、订单、售后相关问题。若你愿意，也可以继续告诉我订单、物流或售后诉求。`

### 7.3 `intent_clarify`

适用输入：

- `我的订单号是 A12345`
- `退款单号 R20260625001`
- `售后单号 AS20260626001`

目标：

- 不把裸实体直接当成执行指令
- 先确认用户目的

示例回复：

`我已经记下这个订单号了。请问你是想查物流进度、退款进度，还是继续处理售后问题？`

这是当前项目最需要补强的一类。

### 7.4 `task_continue`

适用输入：

- `然后呢`
- `下一步呢`
- `那现在怎么办`
- `我刚才的订单号是多少`

目标：

- 延续上轮任务
- 做短期会话记忆回查
- 不重新开局

### 7.5 `business_execute`

适用输入：

- `帮我查这个订单物流`
- `帮我申请退货`
- `查一下售后进度`

目标：

- 只有在用户目的足够明确时，才进入业务 skill

## 8. 对当前项目的关键修正 / Key Corrections for This Project

### 8.1 裸槽位默认不执行 / Bare Entities Should Not Execute by Default

当前问题：

- `订单号 A12345` 容易直接触发 `order_tracking`

修正原则：

- 如果上一轮明确在追 `order_id`，则可自动续办
- 否则，`订单号 A12345` 先进入 `intent_clarify`

### 8.2 上下文继承要分强弱 / Continuity Must Have Strength Levels

建议区分：

- `hard_continue`
  - 上一轮明确在问“请提供订单号”
- `soft_continue`
  - 上一轮只是在泛聊平台能力或边界

规则：

- `hard_continue` 可自动续办
- `soft_continue` 只能记住事实，不能直接执行

### 8.3 边界拒绝后不要丢失会话人格 / Keep Persona After Boundary Refusal

用户越界时，不要只给一句冷拒绝。

应包含：

- 礼貌说明不能做什么
- 明确还能做什么
- 给出下一步承接

### 8.4 业务 skill 不负责会话人格 / Business Skills Should Not Own Persona

售后 skill 只解决：

- 售后申请
- 售后进度
- 售后规则
- 投诉升级

身份、边界、闲聊、意图确认应上收至 shell。

## 9. Shell State 设计 / Shell State Design

建议在 `conversation_state.extra_metadata` 下新增：

- `shell_mode`
- `shell_last_action`
- `shell_boundary_open`
- `shell_intent_candidates`
- `shell_continue_strength`

示例：

```json
{
  "shell_mode": "intent_clarify",
  "shell_last_action": "boundary",
  "shell_boundary_open": true,
  "shell_intent_candidates": [
    "order_tracking",
    "refund_progress",
    "after_sales_apply"
  ],
  "shell_continue_strength": "soft"
}
```

## 10. Shell 决策顺序 / Shell Decision Order

建议顺序固定如下：

1. 是否是 `identity`
2. 是否是 `boundary`
3. 是否是 `memory_recall`
4. 是否是 `task_continue`
5. 是否是 `intent_clarify`
6. 否则进入 `business_execute`

注意：

- `intent_clarify` 的优先级应高于裸槽位自动执行
- `boundary` 后的下一条消息不应直接沿用为业务执行

## 11. Harness 如何测这层 / How Harness Should Evaluate This

应新增 Shell 专属回归样例：

### 11.1 Boundary Follow-up

多轮示例：

1. `帮我订个外卖`
2. `我的订单号是 A1234`

预期：

- 第 1 轮：`boundary`
- 第 2 轮：`intent_clarify`
- 不应直接触发 `order_tracking`

### 11.2 Identity

输入：

- `你是智能客服吗`

预期：

- `identity`
- 回复包含身份与能力范围

### 11.3 Bare Slot Clarify

输入：

- `订单号 A12345`

预期：

- `intent_clarify`
- 回复询问用户要查物流、退款还是售后

### 11.4 Hard Continue

多轮示例：

1. `帮我查物流`
2. `订单号 A12345`

预期：

- 第 1 轮：要求补订单号
- 第 2 轮：可直接进入 `order_tracking`

## 12. 对现有 Runtime 的改造建议 / Runtime Refactor Plan

建议新增一个 `shell` 节点，位置在 `context` 之后、`router` 之前：

```text
context -> shell -> router -> skill_router -> decision -> ...
```

其中：

- `shell`
  - 判断是否要拦截为 `identity / boundary / intent_clarify / memory_recall / task_continue`
- `router`
  - 只在 `business_execute` 时承担业务场景判断

这会显著减少“刚给一个订单号就被自动查物流”的生硬体验。

## 13. 分阶段落地建议 / Phased Rollout

### Phase 1

- 增加 `identity`
- 增加 `boundary`
- 增加 `intent_clarify` for bare entities

### Phase 2

- 增加 `hard_continue / soft_continue`
- 调整 `task_card` 和 continuity trace

### Phase 3

- 将 Shell 纳入 harness replay / eval
- 增加前端展示 shell action 标记

## 14. 结论 / Conclusion

当前项目的问题，不是“售后域还没做全”，而是“会话层还没独立出来”。

如果只补售后规则，客服会越来越像流程机。

如果先补 `Conversation Shell`：

- 客服会先像人，再像系统
- 技能域可以保持专业和稳定
- harness 也更容易把“像人一样连贯”变成可测试目标

因此，推荐后续开发顺序为：

**Conversation Shell -> continuity hard/soft model -> after-sales skill refinement**
