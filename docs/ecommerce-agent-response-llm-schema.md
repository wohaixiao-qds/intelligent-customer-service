# 电商客服 Agent Response LLM Schema 设计

## 1. 文档信息

- 文档名称：电商客服 Agent Response LLM Schema 设计
- 版本：v1.0
- 状态：设计稿
- 更新时间：2026-06-25
- 关联文档：
  - `docs/ecommerce-agent-model-gateway-design.md`
  - `docs/ecommerce-agent-enterprise-runtime-review.md`

## 2. 文档目的

本文档定义 `response` 节点接入 LLM 后的输入输出协议、约束条件、回退策略和质量控制要求，保证：

- 回答自然
- 回答与证据一致
- 澄清话术可控
- 工具结果表达清晰
- 风险场景不乱答

## 3. Response 节点职责

Response 节点只负责“把最终答案说清楚”，不负责：

- 路由决策
- 工具规划
- 检索召回
- 风控裁决

Response 的核心职责是把上游已经确认的结果组织成用户可理解的答案。

## 4. Response LLM 的输入契约

### 4.1 输入来源

Response LLM 的输入建议由以下信息组成：

- 当前用户问题
- Router 输出的 `intent / scenario`
- Decision 输出的 `next_action`
- Retrieval citations
- Tool results
- Risk level
- 缺失槽位
- 澄清原因

### 4.2 输入目标

Response LLM 需要回答以下问题：

- 当前应该直接回答、澄清还是转人工
- 应该如何自然表达工具结果或知识结果
- 回答是否可以被最终交付

### 4.3 输入约束

- 不应让模型重新做路由决策
- 不应让模型自作主张改变 action
- 不应让模型编造证据
- 不应让模型越权修改业务事实

## 5. Response 输出 Schema

### 5.1 必填字段

Response LLM 建议输出以下字段：

- `answer`
- `tone`
- `grounded`
- `answer_strategy`

### 5.2 字段定义

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `answer` | string | 面向用户的最终回复 |
| `tone` | string | 回复语气，如 `professional / warm / concise` |
| `grounded` | boolean | 是否明确基于已知证据或工具结果 |
| `answer_strategy` | string | 当前回复策略，如 `direct_answer / clarify / handoff / tool_summary` |

### 5.3 输出示例

```json
{
  "answer": "我帮你查到了，这笔订单目前还未签收，最新节点是……",
  "tone": "professional",
  "grounded": true,
  "answer_strategy": "tool_summary"
}
```

## 6. Response 模式分类

### 6.1 直接回答

适用于：

- 明确知识问答
- 证据充分
- 风险可控

### 6.2 工具结果总结

适用于：

- 订单查询
- 退款进度
- 账号订单列表
- 售后状态

### 6.3 澄清回复

适用于：

- 信息不足
- 多意图混合
- 低置信证据
- 执行型请求但缺少关键槽位

### 6.4 转人工回复

适用于：

- 高风险投诉
- 工具失败
- 业务边界外请求

## 7. Response 约束规则

### 7.1 事实约束

- 不能编造订单号
- 不能编造退款状态
- 不能编造知识库结论
- 不能超出 citations / tool results 的事实范围

### 7.2 语气约束

- 表达要自然
- 不要过度模板化
- 不要过度口语化
- 不要使用不必要的模糊措辞

### 7.3 动作约束

- `clarify` 时必须明确缺什么信息
- `handoff` 时必须说明为什么转人工
- `reply` 时必须给出可交付答案

## 8. Response Prompt 设计原则

### 8.1 Prompt 必须明确告诉模型

- 使用哪些证据
- 哪些内容不能扩展
- 当前动作是什么
- 哪些信息是可以补充说明的

### 8.2 Prompt 不应包含

- 不相关知识
- 过长提示
- 全量历史聊天
- 未确认的业务事实

## 9. Response 验证与回退

### 9.1 验证项

Response 输出后必须做以下校验：

- `answer` 是否为空
- 是否包含敏感越权内容
- 是否与当前 action 一致
- 是否引用了不存在的事实

### 9.2 回退策略

如果模型输出不合规，按以下顺序回退：

1. 模板式 response
2. `clarify` 兜底话术
3. `handoff` 兜底话术

## 10. Response Trace 建议

建议在 trace 中记录：

- `llm_backend`
- `llm_model`
- `llm_latency_ms`
- `llm_parse_status`
- `answer_strategy`
- `grounded`
- `fallback_from`

## 11. Response 实施建议

### 11.1 P0 实施顺序

1. 定义 Response 输出 schema
2. 定义 Response prompt 模板
3. 接入 Model Gateway
4. 保留模板回复 fallback
5. 记录 trace 字段

### 11.2 成功标准

- 回答自然但不越界
- 澄清话术统一
- 工具结果总结稳定
- 失败时可无感回退

