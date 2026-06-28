# 电商客服全流程 RAG Metadata 规范

## 1. 文档目标

本文档用于定义电商客服全流程 RAG 知识库的统一 metadata 规范。

目标包括：

- 统一知识录入字段
- 统一检索层可消费的业务信号
- 统一 trace 与评测字段语义
- 为后续 schema 升级提供稳定过渡层

当前阶段默认先基于 `knowledge_document.extra_metadata` 落地，不要求立即改数据库主表结构。

## 2. 设计原则

metadata 设计遵循以下原则：

1. `业务域` 与 `知识类型` 分离
2. 优先服务检索与 rerank，不为展示而堆字段
3. 字段命名稳定、值域可控、便于程序消费
4. 先支持 document 级 metadata，必要时再扩 chunk 级 metadata
5. 不依赖单场景特例，面向全流程客服域复用

## 3. 分层模型

建议将知识语义拆为 4 层：

1. `domain`
2. `subdomain`
3. `journey_stage`
4. `scenario`

它们的职责分别是：

- `domain`
  - 表示一级业务域
- `subdomain`
  - 表示域内的知识主题包
- `journey_stage`
  - 表示用户所处的业务旅程阶段
- `scenario`
  - 表示当前知识主要服务的 agent 场景

## 4. 必填字段

以下字段建议作为 document 级 metadata 的必填项：

### 4.1 `domain`

含义：

- 一级业务域

建议值域：

- `product`
- `campaign`
- `payment`
- `order`
- `logistics`
- `invoice`
- `refund`
- `after_sales`
- `complaint`
- `account`

示例：

```json
"domain": "after_sales"
```

### 4.2 `subdomain`

含义：

- 域内二级知识主题

要求：

- 使用稳定 snake_case
- 一个文档只保留一个主 `subdomain`

示例值：

- `warranty_rule`
- `reverse_logistics`
- `refund_timeline`
- `invoice_reissue`
- `coupon_refund`

示例：

```json
"subdomain": "warranty_rule"
```

### 4.3 `journey_stage`

含义：

- 用户所在业务阶段

建议值域：

- `pre_purchase`
- `payment`
- `post_payment`
- `fulfillment`
- `delivery`
- `refund`
- `after_sales`
- `complaint`
- `account_service`

示例：

```json
"journey_stage": "after_sales"
```

### 4.4 `scenario`

含义：

- 当前知识主要支持的 agent 场景

要求：

- 与 runtime 场景名尽量保持一致
- 可为字符串或字符串数组
- 当前阶段建议优先支持数组

示例值：

- `policy_qa`
- `sop_qa`
- `after_sales_apply`
- `refund_progress`
- `complaint_escalation`

示例：

```json
"scenario": ["policy_qa"]
```

### 4.5 `knowledge_type`

含义：

- 知识类型

作用：

- 用于替代当前过载的 `category` 语义
- 可与现有 `category` 做映射

建议值域：

- `policy`
- `sop`
- `product_spec`
- `faq`
- `risk_rule`
- `tool_guide`

示例：

```json
"knowledge_type": "policy"
```

## 5. 推荐字段

以下字段建议在第一阶段接入，但允许部分文档为空。

### 5.1 `risk_level`

含义：

- 该知识本身涉及的业务风险等级

建议值域：

- `low`
- `medium`
- `high`

使用场景：

- 投诉
- 赔偿
- 敏感承诺
- 法务风险

### 5.2 `entities`

含义：

- 当前知识主要关联的实体标签

格式建议：

- 字符串数组
- 单个元素采用 `key:value` 形式

示例：

- `product_category:audio`
- `issue:water_damage`
- `campaign_type:coupon`
- `document_type:invoice`

### 5.3 `product_line`

含义：

- 知识适用的商品线或商品类目

示例值：

- `audio`
- `small_appliance`
- `travel`
- `mother_baby`

### 5.4 `applicable_channel`

含义：

- 适用渠道

建议值域：

- `web`
- `app`
- `mini_program`
- `store`
- `livestream`
- `all`

### 5.5 `applicable_order_type`

含义：

- 适用订单类型

建议值域：

- `normal`
- `presale`
- `b2b`
- `gift`
- `trade_in`
- `all`

### 5.6 `audience`

含义：

- 面向对象

建议值域：

- `customer`
- `agent`
- `supervisor`
- `system`

当前 RAG 主体面向客服知识时，建议默认：

```json
"audience": "agent"
```

## 6. 可选增强字段

以下字段适合第二阶段接入：

### 6.1 `confidence_note`

含义：

- 对知识适用边界的内部说明

用途：

- 帮助答复阶段避免绝对承诺

### 6.2 `requires_tool_followup`

含义：

- 命中该知识后是否常需要继续走工具链路

示例：

- 售后流程说明命中后，后续可能还需查进度

### 6.3 `handoff_trigger_tags`

含义：

- 该知识关联的高风险触发标签

示例：

- `sensitive_after_sales`
- `legal_risk`
- `compensation_risk`

## 7. 字段结构建议

推荐 document 级 `extra_metadata` 结构如下：

```json
{
  "domain": "after_sales",
  "subdomain": "warranty_rule",
  "journey_stage": "after_sales",
  "scenario": ["policy_qa"],
  "knowledge_type": "policy",
  "risk_level": "medium",
  "product_line": "audio",
  "applicable_channel": ["all"],
  "applicable_order_type": ["normal", "presale"],
  "audience": "agent",
  "entities": [
    "product_category:audio",
    "issue:water_damage"
  ]
}
```

## 8. 与现有字段的映射关系

当前项目已有字段与目标 metadata 的建议映射如下：

### 8.1 `category`

当前语义：

- `product / policy / campaign / sop`

目标语义：

- 更接近 `knowledge_type`

建议：

- 保留 `category` 兼容现有逻辑
- 在 metadata 中新增 `knowledge_type`
- 第二阶段逐步让检索和规划层优先使用 `knowledge_type`

### 8.2 `tags`

当前语义：

- 自由标签

建议：

- 继续保留
- 不再承担核心业务语义职责
- domain / stage / scenario 这类结构化语义不要只放在 tags 里

### 8.3 `source` / `source_ref`

建议继续保留，用于：

- 知识溯源
- 版本校验
- 业务责任归属

### 8.4 `priority`

建议继续保留，用于：

- 同类知识排序
- 业务优先文档置顶

## 9. 不同业务域的示例

## 9.1 商品知识

```json
{
  "domain": "product",
  "subdomain": "compatibility_rule",
  "journey_stage": "pre_purchase",
  "scenario": ["product_qa"],
  "knowledge_type": "product_spec",
  "risk_level": "low",
  "product_line": "audio",
  "applicable_channel": ["all"],
  "applicable_order_type": ["all"],
  "audience": "agent",
  "entities": ["product_category:audio", "topic:compatibility"]
}
```

## 9.2 活动知识

```json
{
  "domain": "campaign",
  "subdomain": "coupon_refund_rule",
  "journey_stage": "refund",
  "scenario": ["campaign_qa", "policy_qa"],
  "knowledge_type": "policy",
  "risk_level": "medium",
  "applicable_channel": ["app", "web", "livestream"],
  "applicable_order_type": ["normal", "presale"],
  "audience": "agent",
  "entities": ["campaign_type:coupon", "topic:refund_split"]
}
```

## 9.3 订单物流知识

```json
{
  "domain": "logistics",
  "subdomain": "delivery_exception_rule",
  "journey_stage": "delivery",
  "scenario": ["order_tracking", "sop_qa"],
  "knowledge_type": "sop",
  "risk_level": "medium",
  "applicable_channel": ["all"],
  "applicable_order_type": ["all"],
  "audience": "agent",
  "entities": ["logistics_issue:damaged_package", "topic:signing_exception"]
}
```

## 9.4 售后知识

```json
{
  "domain": "after_sales",
  "subdomain": "reverse_logistics",
  "journey_stage": "after_sales",
  "scenario": ["sop_qa", "after_sales_progress"],
  "knowledge_type": "sop",
  "risk_level": "medium",
  "product_line": "all",
  "applicable_channel": ["all"],
  "applicable_order_type": ["all"],
  "audience": "agent",
  "entities": ["after_sales_type:return", "topic:shipping_back"]
}
```

## 9.5 投诉知识

```json
{
  "domain": "complaint",
  "subdomain": "compensation_risk_rule",
  "journey_stage": "complaint",
  "scenario": ["complaint_escalation"],
  "knowledge_type": "risk_rule",
  "risk_level": "high",
  "applicable_channel": ["all"],
  "applicable_order_type": ["all"],
  "audience": "agent",
  "entities": ["risk:compensation", "risk:legal"]
}
```

## 10. 检索层消费规则

metadata 在检索层建议按以下规则使用：

### 10.1 硬过滤

建议仅对以下字段做硬过滤：

- `tenant_id`
- `status`
- `effective_time`
- 必要时的 `knowledge_type`

### 10.2 软加权

建议以下字段主要用于 boost 或 rerank：

- `domain`
- `subdomain`
- `journey_stage`
- `scenario`
- `risk_level`
- `product_line`
- `entities`

### 10.3 禁止事项

以下做法不建议继续使用：

1. 把 `domain` 直接当成 `category` 过滤
2. 只靠 `tags` 识别业务域
3. 把多个业务语义揉进一个自由字符串字段

## 11. 录入规范

## 11.1 命名规范

- 统一使用 snake_case
- 值域尽量使用可枚举、稳定、短字符串
- 不在 metadata 中混入自然语言长句

## 11.2 场景规范

- `scenario` 应优先复用 runtime 中已有场景名
- 如一个文档适用多个场景，使用数组

## 11.3 entities 规范

- 统一采用 `key:value`
- 同一知识内不要同时写多个语义重复的 entity

## 12. 校验建议

知识录入时建议增加以下校验：

1. `domain` 必须属于允许值域
2. `knowledge_type` 必须属于允许值域
3. `journey_stage` 必须属于允许值域
4. `scenario` 必须为字符串数组或字符串
5. `entities` 必须为字符串数组

## 13. 分阶段落地建议

## 13.1 Phase 1

先落：

- `domain`
- `subdomain`
- `journey_stage`
- `scenario`
- `knowledge_type`
- `entities`

## 13.2 Phase 2

再补：

- `risk_level`
- `product_line`
- `applicable_channel`
- `applicable_order_type`

## 13.3 Phase 3

最后再考虑：

- schema 正式字段化
- metadata 索引化
- chunk 级 metadata 精细化

## 14. 当前推荐动作

基于当前项目状态，建议下一步直接做：

1. 在 seed 脚本中按本规范补 metadata
2. 在知识 schema 中允许 metadata 规范化输入
3. 在 retrieval planner 中消费 `domain` 与 `knowledge_type`
4. 在 trace 中展示检索规划与 metadata 约束

## 15. 最终结论

这份 metadata 规范的核心目的是：

**把当前“按分类检索”的知识库，升级为“按业务域、阶段、场景和知识类型协同工作的全流程客服知识库”。**
