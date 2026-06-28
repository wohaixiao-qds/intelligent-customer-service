# 售后场景树与数量规划

## 1. 设计目标

本文档定义售后场景的目标覆盖范围，给出二级场景、三级节点、样例数量规划和优先级，作为后续售后意图识别与知识建设的统一底稿。

## 2. 场景数量规划

建议首版覆盖：

- 1 个一级业务域：`after_sales`
- 6 个二级场景
- 24 个三级节点
- 至少 96 条标准问法样例

样例数量建议：

- 每个三级节点至少 4 条标准问法
- 每个二级场景至少 2 条边界混淆问法
- 每个高风险二级场景至少 2 条升级类问法

## 3. 二级场景定义

### 3.1 `after_sales_rule`

用户在问售后规则、边界、条件、时效和费用。

### 3.2 `after_sales_process`

用户在问售后流程、入口、操作步骤和需要准备什么。

### 3.3 `after_sales_apply`

用户明确要发起某种售后动作。

### 3.4 `after_sales_progress`

用户在查售后处理状态、节点进度和预计完成时间。

### 3.5 `after_sales_exception`

用户在反馈售后处理过程中发生的异常或中断。

### 3.6 `after_sales_complaint`

用户在表达强烈不满、投诉、争议、赔偿诉求或要求升级。

## 4. 三级节点拆分

### 4.1 `after_sales_rule`

| 三级节点 | 说明 | 典型问法 |
| --- | --- | --- |
| `eligibility_rule` | 是否满足退换修资格 | 这个商品还能退吗 |
| `warranty_scope_rule` | 是否在保修范围内 | 进水了还能保修吗 |
| `fee_rule` | 运费、检测费、维修费承担规则 | 退货运费谁出 |
| `time_limit_rule` | 申请期限、到账时效、处理时效 | 签收几天内可以申请售后 |
| `evidence_rule` | 需要哪些证明材料 | 申请售后需要拍什么照片 |

### 4.2 `after_sales_process`

| 三级节点 | 说明 | 典型问法 |
| --- | --- | --- |
| `application_entry_process` | 从哪里进入售后申请 | 售后入口在哪 |
| `material_preparation_process` | 需要准备哪些信息和材料 | 申请维修要准备什么 |
| `reverse_logistics_process` | 如何寄回、怎么打包、寄到哪里 | 退货怎么寄回去 |
| `completion_timeline_process` | 审核、维修、退款、换货的大致流程与时长 | 售后一般多久处理完 |

### 4.3 `after_sales_apply`

| 三级节点 | 说明 | 典型问法 |
| --- | --- | --- |
| `return_apply` | 发起退货 | 我要退货 |
| `exchange_apply` | 发起换货 | 这个坏了想换一个 |
| `repair_apply` | 发起维修 | 帮我申请维修 |
| `reissue_apply` | 发起补件、补发、重寄 | 少发了一个配件帮我补发 |

### 4.4 `after_sales_progress`

| 三级节点 | 说明 | 典型问法 |
| --- | --- | --- |
| `review_progress` | 审核状态、是否通过、何时处理 | 我的售后申请审核到哪了 |
| `reverse_logistics_progress` | 寄回、收货、签收、退回物流节点 | 我寄回去的件你们收到了吗 |
| `resolution_progress` | 维修、换货、退款、补发结果进度 | 维修到哪一步了 |

### 4.5 `after_sales_exception`

| 三级节点 | 说明 | 典型问法 |
| --- | --- | --- |
| `timeout_exception` | 长时间无人处理、超时未审核 | 为什么几天了还没审核 |
| `return_delivery_exception` | 寄回丢件、拒收、无法签收 | 退回去的件被拒收了怎么办 |
| `quality_dispute_exception` | 对质量或检测结论存在争议 | 你们说不是质量问题我不认可 |
| `refund_resolution_exception` | 退款未到账、维修失败、换货异常 | 换货怎么一直没发出来 |
| `modify_or_repeat_exception` | 申请填错、想撤回、想补材料、重复发起 | 我想修改售后申请信息 |

### 4.6 `after_sales_complaint`

| 三级节点 | 说明 | 典型问法 |
| --- | --- | --- |
| `service_attitude_complaint` | 对客服态度、沟通体验不满 | 你们客服态度太差了 |
| `compensation_complaint` | 要求赔偿、补偿、特殊承诺 | 我要投诉并要求赔偿 |
| `escalation_request_complaint` | 明确要求升级、主管、平台介入 | 给我转主管处理 |

## 5. 场景树

```text
after_sales
├── after_sales_rule
│   ├── eligibility_rule
│   ├── warranty_scope_rule
│   ├── fee_rule
│   ├── time_limit_rule
│   └── evidence_rule
├── after_sales_process
│   ├── application_entry_process
│   ├── material_preparation_process
│   ├── reverse_logistics_process
│   └── completion_timeline_process
├── after_sales_apply
│   ├── return_apply
│   ├── exchange_apply
│   ├── repair_apply
│   └── reissue_apply
├── after_sales_progress
│   ├── review_progress
│   ├── reverse_logistics_progress
│   └── resolution_progress
├── after_sales_exception
│   ├── timeout_exception
│   ├── return_delivery_exception
│   ├── quality_dispute_exception
│   ├── refund_resolution_exception
│   └── modify_or_repeat_exception
└── after_sales_complaint
    ├── service_attitude_complaint
    ├── compensation_complaint
    └── escalation_request_complaint
```

## 6. 优先级建议

### P0：最优先补

- `after_sales_rule`
- `after_sales_process`
- `after_sales_apply`

原因：

- 用户量大
- 风险可控
- 适合优先通过知识和澄清能力补强

### P1：第二优先补

- `after_sales_progress`
- `after_sales_exception`

原因：

- 用户催办和复问频率高
- 对工具和状态数据依赖较强

### P2：持续增强

- `after_sales_complaint`

原因：

- 高风险
- 需要更强的风控、升级和人工交接策略

## 7. 边界原则

### 7.1 与退款进度的边界

- 如果用户在查退款到账、退款审核、退款节点，优先归到退款进度链路
- 如果用户在问售后申请、维修、换货、补件，则归到售后链路

### 7.2 与商品咨询的边界

- 如果用户在问商品参数、兼容性、使用说明，归售前或商品知识
- 如果用户在问故障、保修、能否修、能否换，优先归售后规则

### 7.3 与投诉的边界

- 如果只是表达不满意但仍在正常咨询规则或流程，可保留在原售后二级场景
- 如果出现赔偿、举报、升级处理、强烈投诉，优先归 `after_sales_complaint`

## 8. 后续建议

建议下一步基于本场景树继续补以下资产：

1. 每个三级节点的标准样例集
2. 每个三级节点的边界负样例
3. 每个三级节点的槽位要求
4. 每个三级节点的推荐动作
5. 每个三级节点的知识清单或工具清单
