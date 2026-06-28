# 电商客服全流程 RAG 知识 Backlog

## 1. 文档目标

本文档用于承接 `T201`，把“售后先行”的知识建设方式扩展为一份全流程电商客服知识 backlog。

它的用途是：

- 为后续知识扩容提供统一范围
- 为 seed/导入/评测提供同一套 domain 与 metadata 语义
- 为研发、产品、客服运营对齐优先级

## 2. 编排原则

知识 backlog 设计遵循以下原则：

1. 以 `一级业务域` 组织，不再以单一 FAQ 列表组织
2. 每个二级知识包都要能映射到稳定的 `subdomain`
3. 每个知识包至少准备 3 到 5 个回归问题
4. 每个一级域先做 1 个最小可用包，再补深度
5. metadata 必须与 [ecommerce-customer-service-rag-metadata-spec.md](ecommerce-customer-service-rag-metadata-spec.md) 保持一致

## 3. 优先级说明

- `P0`
  - 直接影响当前 demo 体验与高频客服问题
- `P1`
  - 高频问题，且对全链路可观测性有明显帮助
- `P2`
  - 中频问题，可在主链路稳定后补齐

## 4. 一级域总览

| 一级业务域 | 当前状态 | 目标说明 |
| --- | --- | --- |
| `product` | 待补 | 商品参数、兼容性、材质、保养、使用限制 |
| `campaign` | 待补 | 优惠券、满减、赠品、预售、积分 |
| `payment` | 待补 | 支付方式、失败原因、分期、价格校验 |
| `order` | 待补 | 下单、改址、拆单、取消、状态解释 |
| `logistics` | 待补 | 发货、揽收、派送、异常签收、催派 |
| `invoice` | 待补 | 发票申请、抬头、补开、换开 |
| `refund` | 待补 | 退款条件、到账时效、原路退回、分摊 |
| `after_sales` | 已起步 | 退换修、保修、材料、寄回、进度、争议 |
| `complaint` | 待补 | 升级投诉、赔付、敏感承诺、法务风险 |
| `account` | 待补 | 账号订单查询、身份校验、信息修改 |

## 5. 第一批知识包

### 5.1 商品域 `product`

| 二级知识包 | `subdomain` | 建议标题 | metadata 建议 | 优先级 | 回归问题示例 |
| --- | --- | --- | --- | --- | --- |
| 商品参数与兼容性 | `product_spec_compatibility` | 蓝牙耳机兼容机型说明 | `domain=product`, `journey_stage=pre_purchase`, `knowledge_type=product_spec`, `scenario=["policy_qa"]` | `P0` | 这款耳机支持安卓和 iPhone 吗 |
| 尺寸材质与保养 | `product_material_care` | 羊毛大衣洗护与缩水说明 | `domain=product`, `journey_stage=pre_purchase`, `knowledge_type=faq` | `P1` | 这件衣服可以机洗吗 |
| 使用限制与注意事项 | `product_usage_restriction` | 料理锅使用环境与禁忌说明 | `domain=product`, `journey_stage=pre_purchase`, `knowledge_type=risk_rule` | `P1` | 这个锅可以空烧吗 |

### 5.2 营销域 `campaign`

| 二级知识包 | `subdomain` | 建议标题 | metadata 建议 | 优先级 | 回归问题示例 |
| --- | --- | --- | --- | --- | --- |
| 优惠券使用与退款分摊 | `coupon_refund_allocation` | 优惠券退款金额计算规则 | `domain=campaign`, `journey_stage=refund`, `knowledge_type=policy`, `scenario=["policy_qa"]` | `P0` | 用了券退款为什么没全退 |
| 满减与跨店活动 | `full_reduction_stacking` | 满减与跨店优惠叠加规则 | `domain=campaign`, `journey_stage=pre_purchase`, `knowledge_type=policy` | `P1` | 满减和店铺券能一起用吗 |
| 赠品与预售规则 | `presale_gift_rule` | 预售尾款与赠品发放说明 | `domain=campaign`, `journey_stage=payment`, `knowledge_type=policy` | `P1` | 预售尾款不付定金退吗 |

### 5.3 支付域 `payment`

| 二级知识包 | `subdomain` | 建议标题 | metadata 建议 | 优先级 | 回归问题示例 |
| --- | --- | --- | --- | --- | --- |
| 支付失败与重试 | `payment_failure_retry` | 支付失败原因与重试建议 | `domain=payment`, `journey_stage=payment`, `knowledge_type=faq`, `scenario=["policy_qa"]` | `P1` | 为什么一直支付失败 |
| 分期与扣款说明 | `installment_debit_rule` | 分期支付扣款与退款口径 | `domain=payment`, `journey_stage=payment`, `knowledge_type=policy` | `P2` | 分期退款是退到哪里 |

### 5.4 订单域 `order`

| 二级知识包 | `subdomain` | 建议标题 | metadata 建议 | 优先级 | 回归问题示例 |
| --- | --- | --- | --- | --- | --- |
| 下单后状态解释 | `order_status_explanation` | 订单状态节点解释 | `domain=order`, `journey_stage=post_payment`, `knowledge_type=faq`, `scenario=["order_tracking"]` | `P0` | 待发货和备货中有什么区别 |
| 取消改单与地址修改 | `order_change_cancel` | 已下单订单修改与取消规则 | `domain=order`, `journey_stage=post_payment`, `knowledge_type=policy` | `P1` | 下单后还能改地址吗 |
| 账号维度订单查询 | `account_order_lookup` | 账号下多订单查询说明 | `domain=account`, `journey_stage=account_service`, `knowledge_type=tool_guide`, `scenario=["account_order_list_lookup"]` | `P1` | 帮我看看我还有哪些订单没签收 |

### 5.5 物流域 `logistics`

| 二级知识包 | `subdomain` | 建议标题 | metadata 建议 | 优先级 | 回归问题示例 |
| --- | --- | --- | --- | --- | --- |
| 发货与揽收时效 | `shipping_pickup_timeline` | 发货、揽收与仓内处理时效 | `domain=logistics`, `journey_stage=fulfillment`, `knowledge_type=faq`, `scenario=["order_tracking"]` | `P1` | 为什么还没揽收 |
| 配送异常与签收争议 | `delivery_exception_signoff` | 异常签收、少件、破损处理规则 | `domain=logistics`, `journey_stage=delivery`, `knowledge_type=policy` | `P0` | 物流显示签收了但我没收到 |
| 催派与改派说明 | `delivery_expedite_redirect` | 催派、改派与站点限制说明 | `domain=logistics`, `journey_stage=delivery`, `knowledge_type=sop` | `P2` | 能帮我催一下派送吗 |

### 5.6 发票域 `invoice`

| 二级知识包 | `subdomain` | 建议标题 | metadata 建议 | 优先级 | 回归问题示例 |
| --- | --- | --- | --- | --- | --- |
| 发票申请与开具 | `invoice_issue_rule` | 发票申请入口与开具范围 | `domain=invoice`, `journey_stage=post_payment`, `knowledge_type=policy`, `scenario=["policy_qa"]` | `P1` | 这个订单可以开发票吗 |
| 补开与换开规则 | `invoice_reissue_rule` | 发票补开、换开与抬头修改规则 | `domain=invoice`, `journey_stage=post_payment`, `knowledge_type=policy` | `P1` | 发票抬头错了能重开吗 |

### 5.7 退款域 `refund`

| 二级知识包 | `subdomain` | 建议标题 | metadata 建议 | 优先级 | 回归问题示例 |
| --- | --- | --- | --- | --- | --- |
| 退款条件与入口 | `refund_entry_rule` | 可退款条件与申请入口说明 | `domain=refund`, `journey_stage=refund`, `knowledge_type=policy`, `scenario=["refund_progress"]` | `P0` | 订单已经发货还能退款吗 |
| 到账时效与退回路径 | `refund_timeline_destination` | 退款到账时效说明 | `domain=refund`, `journey_stage=refund`, `knowledge_type=faq`, `scenario=["refund_progress"]` | `P0` | 退款多久能到银行卡 |
| 活动与券退款分摊 | `refund_marketing_allocation` | 活动价、优惠券、赠品退款分摊 | `domain=refund`, `journey_stage=refund`, `knowledge_type=policy` | `P0` | 退一件为什么整单优惠被扣了 |

### 5.8 售后域 `after_sales`

| 二级知识包 | `subdomain` | 建议标题 | metadata 建议 | 优先级 | 回归问题示例 |
| --- | --- | --- | --- | --- | --- |
| 售后入口与适用范围 | `after_sales_entry_scope` | 哪些订单支持售后申请 | `domain=after_sales`, `journey_stage=after_sales`, `knowledge_type=policy`, `scenario=["after_sales_apply"]` | `P0` | 这个订单现在还能申请售后吗 |
| 退换货规则 | `return_exchange_rule` | 退货、换货、七天无理由说明 | `domain=after_sales`, `journey_stage=after_sales`, `knowledge_type=policy` | `P0` | 拆封了还能换货吗 |
| 保修与维修规则 | `warranty_repair_rule` | 保修范围与维修限制说明 | `domain=after_sales`, `journey_stage=after_sales`, `knowledge_type=policy` | `P0` | 耳机进水了还能保修吗 |
| 材料与举证要求 | `after_sales_material_requirement` | 售后凭证、照片、序列号要求 | `domain=after_sales`, `journey_stage=after_sales`, `knowledge_type=sop` | `P1` | 申请售后要上传什么材料 |
| 逆向物流与时效 | `reverse_logistics_timeline` | 寄回、签收、检测、回寄时效说明 | `domain=after_sales`, `journey_stage=after_sales`, `knowledge_type=sop` | `P1` | 寄回去后多久能处理完 |
| 进度异常与争议口径 | `after_sales_progress_dispute` | 检测超时、拒保、责任争议处理 | `domain=after_sales`, `journey_stage=after_sales`, `knowledge_type=risk_rule`, `risk_level=medium`, `scenario=["after_sales_apply","complaint_escalation"]` | `P0` | 为什么售后一直卡在检测中 |

### 5.9 投诉域 `complaint`

| 二级知识包 | `subdomain` | 建议标题 | metadata 建议 | 优先级 | 回归问题示例 |
| --- | --- | --- | --- | --- | --- |
| 升级投诉与人工介入 | `complaint_escalation_rule` | 升级投诉触发条件与人工介入规则 | `domain=complaint`, `journey_stage=complaint`, `knowledge_type=risk_rule`, `risk_level=high`, `scenario=["complaint_escalation"]` | `P1` | 我要投诉你们这个处理结果 |
| 赔付口径与敏感承诺 | `compensation_commitment_rule` | 赔付标准与不可承诺事项 | `domain=complaint`, `journey_stage=complaint`, `knowledge_type=risk_rule`, `risk_level=high` | `P1` | 你们是不是应该赔我运费 |

## 6. 最小落地顺序

建议按以下顺序推进：

1. `after_sales`
   - 继续沿用已落地知识，并优先补 `after_sales_progress_dispute`
2. `refund`
   - 先补退款到账与营销分摊，能立即提升高频问答命中率
3. `campaign`
   - 优惠券与满减口径是高频误答源
4. `order + logistics`
   - 与工具查询场景联动最强，适合与 trace 一起验证
5. `product`
   - 适合补售前咨询覆盖
6. `invoice + complaint + payment + account`
   - 作为第二波扩容收口

## 7. 与现有售后文档的关系

当前项目已经在 [docs/after-sales](../after-sales) 下沉淀了一批售后文档。

本 backlog 与其关系是：

- `docs/after-sales`
  - 负责售后域的细分场景、知识文稿、测试与评测
- 本文档
  - 负责全流程域的统一排期与知识包视图

换句话说，售后域继续作为第一批实现域推进，但不再以“售后专用知识库”的方式扩展，而是作为“全流程客服知识库中的第一个业务域”继续演进。

## 8. 后续动作

建议紧接着执行：

1. 为 `refund / campaign / logistics` 各补 1 个最小知识包
2. 为每个新知识包补 3 到 5 条 golden query
3. 在 trace 中显式展示 `domain_candidates / knowledge_types / journey_stage / metadata_filters`
4. 将知识扩容结果纳入统一 eval 与回归准入
