# 电商客服全流程 RAG 知识库架构方案

## 1. 文档目标

本文档用于定义当前项目下一阶段的 RAG 改造方向。

范围不是“售后 RAG 单场景优化”，而是：

- 面向电商客服全流程
- 统一建设知识模型
- 统一建设检索与召回策略
- 统一建设评测与扩容机制

售后只是当前已落地的第一批业务域，不再单独演化成一套平行体系。

## 2. 结论先行

## 2.1 当前方向是否有问题

结论：

- 方向本身没有问题
- 但当前实现不能继续沿着“场景打补丁”的方式扩张
- 必须尽快升级为“业务域驱动的全流程 RAG”

## 2.2 当前最关键的结构性问题

当前系统的主要问题不是 embedding 或向量库本身，而是 RAG 上游输入和知识建模还不够稳。

最核心的 4 个问题：

1. `业务域` 与 `知识分类` 混用
2. 检索入口仍以单一 `category` 为主过滤条件
3. 知识库只具备首批售后内容，还不具备全流程客服覆盖
4. 评测和回归仍以单场景修复为主，缺少全流程知识命中验证

## 3. 当前现状

## 3.1 当前 Runtime 链路

当前链路是：

```text
context
-> router
-> route_check
-> decision
-> [retrieval -> evidence -> answer_check -> response | tool -> response | response]
-> guardrail
```

这条链路本身可以继续沿用，不需要重建一套新 runtime。

## 3.2 当前知识模型

当前知识表核心字段包括：

- `title`
- `category`
- `tags`
- `source`
- `priority`
- `effective_from`
- `effective_to`
- `extra_metadata`

当前 chunk 级数据包括：

- `content`
- `summary`
- `keywords`
- `embedding`

这个模型具备继续扩展的基础，尤其是 `extra_metadata` 足够承接下一阶段的业务域信息。

## 3.3 当前检索模型

当前检索请求主字段仍较简单：

- `query`
- `mode`
- `top_k`
- `category`
- `effective_at`

当前问题在于：

- `category` 同时承载了“知识分类过滤”的职责
- 但上游又会产生 `after_sales` 这类业务域提示
- 一旦把业务域提示直接当作知识分类过滤，RAG 会出现误过滤

这说明当前检索模型对全流程扩展还不够健壮。

## 4. 设计原则

下一阶段 RAG 方案遵循以下原则：

1. 业务域与知识分类彻底分离
2. RAG 面向全流程客服域，而不是单场景
3. 检索采用“硬过滤 + 软加权 + 混合召回”
4. Router 只负责分流，不再直接充当知识分类器
5. 先复用现有表结构，再逐步升级索引与 schema
6. 每个扩展阶段都必须可评测、可回归、可解释

## 5. 目标架构

推荐的目标架构如下：

```text
用户问题
  -> context_builder
  -> router
  -> route_check
  -> decision
  -> retrieval planner
  -> hybrid retrieval
  -> rerank
  -> evidence
  -> answer_check
  -> response
  -> guardrail
```

这里的重点变化是：

- 在 `decision` 和 `retrieval` 之间补一个轻量 `retrieval planner`
- 由它负责把上游意图信号转换成检索约束与加权信号
- 而不是直接把 `category_hint` 传给检索层做硬过滤

## 6. 全流程知识域设计

## 6.1 一级业务域

建议统一建设以下一级业务域：

1. `product`
2. `campaign`
3. `payment`
4. `order`
5. `logistics`
6. `invoice`
7. `refund`
8. `after_sales`
9. `complaint`
10. `account`

## 6.2 每个业务域的典型问题

### `product`

- 参数规格
- 尺寸材质
- 使用保养
- 兼容性
- 适配关系

### `campaign`

- 优惠券
- 满减
- 赠品
- 预售
- 积分
- 企业采购优惠

### `payment`

- 支付失败
- 定金尾款
- 支付方式限制
- 取消支付

### `order`

- 下单后修改
- 订单状态
- 订单取消
- 拆单合单规则

### `logistics`

- 发货时效
- 物流轨迹
- 签收异常
- 催派
- 丢件破损

### `invoice`

- 开票
- 补开
- 普票专票
- 发票抬头

### `refund`

- 退款条件
- 退款进度
- 到账时效
- 优惠分摊

### `after_sales`

- 退换规则
- 维修保修
- 申请流程
- 材料凭证
- 售后进度
- 售后异常

### `complaint`

- 投诉升级
- 赔偿争议
- 法律风险
- 敏感承诺

### `account`

- 账号订单汇总
- 身份校验
- 联系方式确认

## 7. 知识模型升级方案

## 7.1 不再只依赖 `category`

当前 `category` 仍可保留，但其职责要收窄为“知识类型”而不是“业务域”。

建议保留或调整为以下值：

- `policy`
- `sop`
- `product`
- `campaign`
- `faq`
- `risk_rule`

## 7.2 在 `extra_metadata` 中新增业务字段

第一阶段不必立刻改表，可先使用 `extra_metadata` 承载以下信息：

- `domain`
- `subdomain`
- `journey_stage`
- `scenario`
- `risk_level`
- `product_line`
- `applicable_order_type`
- `applicable_channel`
- `entities`

示例：

```json
{
  "domain": "after_sales",
  "subdomain": "warranty",
  "journey_stage": "after_sales",
  "scenario": "after_sales_rule",
  "risk_level": "medium",
  "entities": ["product_category:audio", "issue:water_damage"]
}
```

## 7.3 第二阶段再升正式字段

当知识规模和查询频率稳定后，再把高频字段升成正式列与索引，例如：

- `domain`
- `journey_stage`
- `risk_level`

## 8. 检索链路改造方案

## 8.1 当前问题

当前检索层的问题是：

- 只有一个 `category` 过滤入口
- 这会导致域提示和知识分类耦合
- 无法表达“售后规则”这种复合检索意图

## 8.2 目标检索输入

推荐把检索输入扩展为：

- `query`
- `mode`
- `top_k`
- `knowledge_types`
- `domain_candidates`
- `journey_stage`
- `effective_at`
- `risk_level`
- `metadata_filters`

其中：

- `knowledge_types` 是真实知识类型过滤
- `domain_candidates` 是业务域候选，用于加权，不一定做硬过滤

## 8.3 检索策略

建议采用三层策略：

### 第一层：硬过滤

只保留真正稳定且不会误伤的过滤条件：

- `tenant_id`
- `published`
- `effective_time`

必要时可补：

- `knowledge_type`
- `channel`

### 第二层：软加权

以下字段不建议直接做硬过滤，更适合做 boost：

- `domain`
- `journey_stage`
- `scenario`
- `product_line`
- `risk_level`

### 第三层：混合召回

仍保留：

- keyword recall
- vector recall
- hybrid fusion

但在 rerank 中新增业务加权项：

- lexical score
- semantic score
- domain match score
- freshness score
- priority score
- effective score

## 8.4 Retrieval Planner

建议新增一个轻量的 `retrieval planner`，负责将上游信号转为检索约束。

输入：

- `scenario`
- `route_signals`
- `topic_signals`
- `resolved_facts`

输出：

- `knowledge_types`
- `domain_candidates`
- `journey_stage`
- `metadata_filters`

例如：

- `耳机进水了还能保修吗？`

可转为：

- `knowledge_types = ['policy', 'product']`
- `domain_candidates = ['after_sales', 'product']`
- `journey_stage = 'after_sales'`

而不是简单地：

- `category = after_sales`

## 9. Router 与 RAG 的职责边界

未来应明确：

### Router 负责

- 判断是否走知识问答
- 判断是否走工具查询
- 判断是否走转人工
- 给出业务域候选与阶段信号

### RAG 负责

- 在知识库中做跨域召回
- 结合业务域和知识类型做排序
- 提供最合适的证据块

### Tool 负责

- 实时数据查询
- 进度、状态、工单、订单等动态信息

### Guardrail 负责

- 高风险问题兜底
- 敏感投诉与赔付场景限制

## 10. 知识建设策略

## 10.1 不再单点补文档

知识库建设不建议继续按“哪个 case 没过就补一篇”推进。

建议改为：

- 先定义全流程域地图
- 再为每个域定义最小知识包
- 最后按优先级分期补齐

## 10.2 第一批全流程知识包建议

建议优先建设以下知识包：

1. 商品参数与兼容性
2. 活动优惠与退款分摊
3. 订单状态与履约规则
4. 物流异常与签收处理
5. 发票开具与补开规则
6. 退款到账与升级处理
7. 售后规则与流程
8. 投诉升级与风险口径

## 10.3 售后在其中的位置

售后不再单独定义成一套特殊库，而是作为全流程知识包中的一个域。

这意味着：

- 售后知识继续保留并扩展
- 但其 metadata 规范与其余业务域统一
- 后续商品、退款、物流、发票也采用同样结构接入

## 11. 评测与回归体系

建议将评测拆成 4 层：

## 11.1 路由评测

验证：

- 是否正确分到 knowledge / tool / handoff
- 是否给出正确 domain 候选

## 11.2 检索评测

验证：

- 是否命中正确标题
- 是否命中正确 chunk
- Recall@K 是否达标

## 11.3 引用评测

验证：

- citation 是否与回答一致
- 是否误引不相关知识

## 11.4 回复评测

验证：

- 是否输出正确口径
- 是否误澄清
- 是否误转人工
- 是否承诺了不该承诺的内容

## 12. 分期实施计划

## 12.1 Phase 1：模型纠偏

目标：

- 分离 `domain` 与 `knowledge_type`
- 去除伪分类误过滤

交付：

- retrieval planner 设计稿
- category / domain 输入改造
- 首批回归测试

## 12.2 Phase 2：元数据接入

目标：

- 在 `extra_metadata` 中接入业务域字段
- 检索层支持 metadata boost

交付：

- metadata 规范
- seed / 知识接入脚本升级
- rerank 加权改造

## 12.3 Phase 3：全流程知识扩容

目标：

- 从售后扩展到商品、活动、订单、物流、发票、退款、投诉

交付：

- 全流程首批知识包
- 每个域的最小 eval 集

## 12.4 Phase 4：Schema 与索引升级

目标：

- 将高频 metadata 字段正式结构化
- 建立更稳定的查询与统计能力

交付：

- schema 迁移
- 检索索引优化
- trace 字段升级

## 13. 当前阶段的推荐动作

结合当前项目状态，建议按以下顺序推进：

1. 先修正并统一 RAG 输入模型
2. 再设计全流程知识 metadata 规范
3. 再扩充非售后业务域知识
4. 最后补全流程评测与回归

## 14. 最终判断

当前流程并非需要推翻重做。

更准确的判断是：

- Runtime 主链路可以保留
- 售后作为第一批业务域是合理的
- 当前真正需要系统性升级的是 RAG 知识模型、检索输入和知识建设方式

因此，后续工作的主线应是：

**把当前“售后先行”的实现，升级为“电商客服全流程 domain-aware RAG 知识体系”。**
