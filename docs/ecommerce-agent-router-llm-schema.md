# 电商客服 Agent Router LLM Schema 设计

## 1. 文档信息

- 文档名称：电商客服 Agent Router LLM Schema 设计
- 版本：v1.0
- 状态：设计稿
- 更新时间：2026-06-25
- 关联文档：
  - `docs/ecommerce-agent-model-gateway-design.md`
  - `docs/ecommerce-agent-enterprise-runtime-review.md`

## 2. 文档目的

本文档定义 `router` 节点接入 LLM 后的输入输出协议、约束条件、校验方式和 fallback 策略，保证：

- 路由结果结构稳定
- 场景切换可控
- 多意图问题可识别
- 结果可回退到规则路由

## 3. Router 节点职责

Router 节点只负责“理解当前用户想干什么”，不负责：

- 工具调用
- 知识检索
- 答复生成
- 风控裁决

Router 的核心职责是输出一个可被后续节点消费的结构化路由结果。

## 4. Router LLM 的输入契约

### 4.1 输入来源

Router LLM 的输入建议由以下信息组成：

- 当前用户消息
- 最近 3 到 6 轮对话
- 当前会话阶段
- 已解析槽位
- 已确认事实
- 可选场景枚举
- 路由历史

### 4.2 输入目标

Router LLM 需要回答以下问题：

- 用户当前是在问规则、查状态、要执行动作，还是要转人工
- 是否存在多意图混合
- 当前最合适的场景是什么
- 是否需要继续澄清

### 4.3 输入约束

- 不应暴露无关长上下文
- 不应把所有历史消息原样灌入
- 不应让模型自由发散输出业务建议
- 不应让模型越权决定最终执行动作

## 5. Router 输出 Schema

### 5.1 必填字段

Router LLM 建议输出以下字段：

- `intent`
- `scenario`
- `confidence`
- `is_multi_intent`
- `decision_reason`

### 5.2 字段定义

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `intent` | string | 顶层意图，如 `product / policy / campaign / sop / transaction / unknown` |
| `scenario` | string | 细分场景，如 `order_tracking / refund_progress / account_order_list_lookup` |
| `confidence` | number | 路由置信度，0 到 1 |
| `is_multi_intent` | boolean | 是否存在多个并列诉求 |
| `decision_reason` | string | 路由依据说明 |

### 5.3 输出示例

```json
{
  "intent": "transaction",
  "scenario": "order_tracking",
  "confidence": 0.91,
  "is_multi_intent": false,
  "decision_reason": "用户明确在询问订单物流进度，且包含订单/到哪等轨迹表达。"
}
```

## 6. Router 可接受的意图与场景

### 6.1 意图枚举

建议首期支持：

- `product`
- `policy`
- `campaign`
- `sop`
- `transaction`
- `unknown`

### 6.2 场景枚举

建议首期支持：

- `campaign_qa`
- `policy_qa`
- `product_qa`
- `sop_qa`
- `order_tracking`
- `refund_progress`
- `account_order_list_lookup`
- `after_sales_apply`
- `complaint_escalation`
- `unknown_qa`

## 7. Router 约束规则

### 7.1 业务约束

- 不允许输出未注册场景
- 不允许把执行型请求硬路由为纯知识问答
- 不允许把多个并列诉求压成单一场景
- 不允许忽略明显的交易服务、退款、投诉信号

### 7.2 结构约束

- `confidence` 必须在 `0~1` 之间
- `scenario` 必须属于允许枚举
- `decision_reason` 必须是可读中文说明
- `is_multi_intent` 必须和问题内容一致

### 7.3 业务优先级

推荐优先级如下：

1. 高风险投诉
2. 实时交易查询
3. 明确执行请求
4. 知识问答
5. 信息不足澄清

## 8. Router Prompt 设计原则

### 8.1 Prompt 必须明确告诉模型

- 只能在给定枚举中选择
- 不确定时优先输出 `unknown` 或触发澄清
- 多意图不能强行合并
- 执行类问题不能伪装成知识问答

### 8.2 Prompt 不应包含

- 不必要的长篇政策说明
- 完整历史消息原文
- 无关知识库内容
- 未来不允许出现的场景名

## 9. Router 验证与回退

### 9.1 验证项

Router 输出后必须做以下校验：

- JSON 是否可解析
- 字段是否齐全
- 枚举是否合法
- `confidence` 是否在合法区间

### 9.2 回退策略

如果模型输出不合规，按以下顺序回退：

1. 规则 Router
2. 规则 `route_check`
3. `clarify`

## 10. Router Trace 建议

建议在 trace 中记录：

- `llm_backend`
- `llm_model`
- `llm_latency_ms`
- `llm_parse_status`
- `intent`
- `scenario`
- `confidence`
- `decision_reason`

## 11. Router 实施建议

### 11.1 P0 实施顺序

1. 定义 Router 输出 schema
2. 定义 Router prompt 模板
3. 接入 Model Gateway
4. 保留规则 Router fallback
5. 加入 trace 字段

### 11.2 成功标准

- 能稳定输出合法 JSON
- 能覆盖当前业务场景枚举
- 失败时能无感回退到规则路由

