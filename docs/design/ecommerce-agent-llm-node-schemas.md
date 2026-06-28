# 电商客服 Agent LLM 节点 Schema 设计

本文档统一约定 `router` 与 `response` 两个节点接入 LLM 后的输入输出协议、约束、校验与回退策略。两节点共用 Model Gateway（见 `ecommerce-agent-model-gateway-design.md`），共用统一 trace 与 fallback 原则，故合并为一份；各自分章定义。

通用约定：
- 两个节点都**只做本职**：Router 只判断「用户想干什么」，Response 只「把答案说清楚」，均不越权做路由裁决、工具规划、检索召回、风控裁决。
- 都必须能**无感回退**：LLM 输出不合规则降级到规则/模板链路，绝不阻塞主流程。
- 都遵循「输入收口、输出结构化、枚举封闭、证据不外扩」。

---

## 第 1 章 Router 节点 Schema

### 1.1 输入契约

输入建议由以下信息组成：

- 当前用户消息
- 最近 3–6 轮对话
- 当前会话阶段
- 已解析槽位 / 已确认事实
- 可选场景枚举
- 路由历史

输入约束：

- 不暴露无关长上下文，不把全量历史原样灌入
- 不让模型自由发散业务建议，不让模型越权决定最终执行动作

### 1.2 输出 Schema

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `intent` | string | 顶层意图：`product / policy / campaign / sop / transaction / unknown` |
| `scenario` | string | 细分场景（见 1.3 枚举） |
| `confidence` | number | 路由置信度，0–1 |
| `is_multi_intent` | boolean | 是否存在多个并列诉求 |
| `decision_reason` | string | 路由依据（可读中文） |

示例：

```json
{
  "intent": "transaction",
  "scenario": "order_tracking",
  "confidence": 0.91,
  "is_multi_intent": false,
  "decision_reason": "用户明确在询问订单物流进度，且包含订单/到哪等轨迹表达。"
}
```

### 1.3 意图与场景枚举

意图（首期）：`product / policy / campaign / sop / transaction / unknown`

场景（首期）：`campaign_qa / policy_qa / product_qa / sop_qa / order_tracking / refund_progress / account_order_list_lookup / after_sales_apply / complaint_escalation / unknown_qa`

### 1.4 约束

业务约束：
- 不允许输出未注册场景
- 不允许把执行型请求硬路由为纯知识问答
- 不允许把多个并列诉求压成单一场景
- 不允许忽略明显的交易 / 退款 / 投诉信号

结构约束：
- `confidence` ∈ [0,1]
- `scenario` 必须属于允许枚举
- `decision_reason` 必须可读
- `is_multi_intent` 必须与问题内容一致

业务优先级：高风险投诉 > 实时交易查询 > 明确执行请求 > 知识问答 > 信息不足澄清。

### 1.5 Prompt 原则

Prompt 必须明确告诉模型：只能在给定枚举中选择；不确定时优先输出 `unknown` 或触发澄清；多意图不能强行合并；执行类问题不能伪装成知识问答。

Prompt 不应包含：长篇政策说明、完整历史原文、无关知识库内容、未来才允许的场景名。

### 1.6 验证与回退

验证项：JSON 可解析、字段齐全、枚举合法、`confidence` 在区间内。

回退顺序：规则 Router → 规则 `route_check` → `clarify`。

### 1.7 Trace

记录 `llm_backend / llm_model / llm_latency_ms / llm_parse_status / intent / scenario / confidence / decision_reason`。

---

## 第 2 章 Response 节点 Schema

### 2.1 输入契约

输入建议由以下信息组成：

- 当前用户问题
- Router 输出的 `intent / scenario`
- Decision 输出的 `next_action`
- Retrieval citations
- Tool results
- Risk level
- 缺失槽位 / 澄清原因

输入约束：

- 不让模型重新做路由决策、不自作主张改 action
- 不让模型编造证据或越权修改业务事实

### 2.2 输出 Schema

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `answer` | string | 面向用户的最终回复 |
| `tone` | string | 语气：`professional / warm / concise` |
| `grounded` | boolean | 是否明确基于已知证据或工具结果 |
| `answer_strategy` | string | 策略：`direct_answer / clarify / handoff / tool_summary` |

示例：

```json
{
  "answer": "我帮你查到了，这笔订单目前还未签收，最新节点是……",
  "tone": "professional",
  "grounded": true,
  "answer_strategy": "tool_summary"
}
```

### 2.3 模式分类

- **直接回答**：明确知识问答、证据充分、风险可控。
- **工具结果总结**：订单查询、退款进度、账号订单列表、售后状态。
- **澄清回复**：信息不足、多意图混合、低置信证据、执行型请求缺关键槽位。
- **转人工回复**：高风险投诉、工具失败、业务边界外请求。

### 2.4 约束

事实约束：不能编造订单号 / 退款状态 / 知识库结论，不能超出 citations 与 tool results 的事实范围。

语气约束：表达自然，不过度模板化、不过度口语化、不用模糊措辞。

动作约束：`clarify` 必须明确缺什么信息；`handoff` 必须说明为什么转人工；`reply` 必须给出可交付答案。

### 2.5 Prompt 原则

Prompt 必须明确告诉模型：使用哪些证据、哪些内容不能扩展、当前动作是什么、哪些信息可补充说明。

Prompt 不应包含：不相关知识、过长提示、全量历史聊天、未确认的业务事实。

### 2.6 验证与回退

验证项：`answer` 非空、不含敏感越权内容、与当前 action 一致、未引用不存在的事实。

回退顺序：模板式 response → `clarify` 兜底话术 → `handoff` 兜底话术。

### 2.7 Trace

记录 `llm_backend / llm_model / llm_latency_ms / llm_parse_status / answer_strategy / grounded / fallback_from`。

### 2.8 实施成功标准

- 回答自然但不越界
- 澄清话术统一
- 工具结果总结稳定
- 失败时可无感回退
