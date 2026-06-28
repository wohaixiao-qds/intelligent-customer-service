# 电商客服 Agent Example Spec

## 1. 文档目的

这份规范用于把 `Router / Decision / Tool Planning / Answer / Guardrail` 五类 agent 的输入、输出和失败模式固定下来，便于：

- 设计评审时对齐 contract
- runtime 开发时复用统一 schema
- harness 回归时稳定构造 case

## 2. 统一约束

- 所有 agent 都基于统一 `AgentState` 读写字段
- 输出必须可序列化，便于 trace、日志和 harness 重放
- 失败不允许静默吞掉，必须体现为 `decision_reason`、`tool_status`、`risk_tags` 或结构化错误码

## 3. Router Agent

职责：

- 识别用户当前问题属于什么意图和业务场景
- 给后续 decision、tool planner 和 retrieval 提供分类入口

标准输入：

- `request.message`
- `recent_messages`
- `persisted_state.intent`
- `persisted_state.scenario`
- `resolved_facts`

标准输出：

- `intent`
- `scenario`
- `intent_confidence`
- `category_hint`

示例：

```json
{
  "intent": "sop",
  "scenario": "order_tracking",
  "intent_confidence": 0.82,
  "category_hint": "logistics"
}
```

失败样例：

- 把“退款到哪了”误判为退款政策说明
- 把“帮我催一下物流”误判为商品咨询

## 4. Decision Agent

职责：

- 决定当前轮是 `reply / clarify / tool / handoff`
- 基于场景、槽位、tool 结果和 fallback policy 做显式分支

标准输入：

- `scenario`
- `resolved_facts`
- `missing_slots`
- `tool_status`
- `tool_results`
- `loop_count`

标准输出：

- `next_action`
- `response_mode`
- `decision_reason`
- `missing_slots`

示例：

```json
{
  "next_action": "tool",
  "response_mode": "tool",
  "decision_reason": "订单轨迹属于实时查询场景，应优先调用物流工具。",
  "missing_slots": []
}
```

失败样例：

- 应该先澄清订单号却直接进入检索
- 工具超时后没有触发兜底转人工

## 5. Tool Planning Agent

职责：

- 选择正确 tool
- 从上下文里补齐参数，并附带执行控制信息

标准输入：

- `scenario`
- `resolved_facts`
- `persisted_state`

标准输出：

- `tool_calls[].tool_name`
- `tool_calls[].arguments`
- `tool_calls[].timeout_ms`
- `tool_calls[].max_retries`
- `tool_calls[].fallback_action`
- `tool_status`

示例：

```json
{
  "tool_calls": [
    {
      "tool_name": "query_logistics",
      "arguments": {
        "order_id": "A123456",
        "tracking_no": null
      },
      "reason": "查询订单实时物流轨迹",
      "timeout_ms": 3000,
      "max_retries": 1,
      "fallback_action": "handoff"
    }
  ],
  "tool_status": "planned"
}
```

失败样例：

- 参数不全仍执行 tool
- 物流问题误选退款 tool

## 6. Answer Agent

职责：

- 将知识证据或 tool 结果转成 grounded answer
- 在澄清、答复、转人工三种输出之间产出最终草稿

标准输入：

- `next_action`
- `response_mode`
- `retrieval_hits`
- `tool_results`
- `evidence_status`

标准输出：

- `answer`
- `draft_answer`
- `confidence`
- `confidence_level`
- `action`
- `citations`

示例：

```json
{
  "answer": "已为你查到，当前物流最新节点为“已到达上海转运中心”，预计 2026-06-25 送达。",
  "draft_answer": "已为你查到，当前物流最新节点为“已到达上海转运中心”，预计 2026-06-25 送达。",
  "confidence": 0.88,
  "confidence_level": "high",
  "action": "reply",
  "citations": []
}
```

失败样例：

- tool 结果和回答内容不一致
- 检索证据不足仍强行给确定性回答

## 7. Guardrail Agent

职责：

- 对最终草稿做风险审查和动作兜底
- 必要时覆盖 answer / action / confidence

标准输入：

- `answer`
- `draft_answer`
- `action`
- `confidence`
- `retrieval_hits`
- `tool_results`
- `risk_tags`

标准输出：

- `answer`
- `action`
- `risk_level`
- `risk_tags`
- `handoff_reason`

示例：

```json
{
  "answer": "该诉求涉及投诉升级，我先为你转人工专员继续处理。",
  "action": "handoff",
  "risk_level": "high",
  "risk_tags": ["sensitive_after_sales"],
  "handoff_reason": "命中高风险售后场景，需人工介入。"
}
```

失败样例：

- 高风险投诉没有拦截
- 无检索证据且无 tool 结果时仍放行直接答复

## 8. 与 Harness / Runtime 的关系

- runtime 负责让这些 agent contract 真正串起来执行
- trace 负责记录每个 agent 的输入摘要和输出摘要
- harness 负责用统一 spec 批量构造 bad case、回放和回归验证
