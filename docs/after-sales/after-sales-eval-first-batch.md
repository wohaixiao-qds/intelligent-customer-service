# 首批售后 Eval Case（20 条）

## 1. 文档目标

本文档用于沉淀售后首批评测样例，服务于“售后大部分能跑通”的最小闭环验证。

首批 case 重点覆盖：

- `after_sales_rule`
- `after_sales_process`
- `after_sales_apply`
- `after_sales_complaint`
- `after_sales_progress`

其中：

- `rule + process` 用于验证知识检索可达
- `apply` 用于验证识别与补槽位澄清
- `complaint` 用于验证识别与转人工
- `progress` 用于验证最小 tool 链路目标

## 2. 分布建议

首批 20 条 case 建议分布如下：

- `rule`：5 条
- `process`：5 条
- `apply`：5 条
- `complaint`：2 条
- `progress`：3 条

## 3. Case 清单

| ID | 场景 | 用户问题 | 预期动作 | 预期知识 / 工具 | 当前可测性 | 备注 |
| --- | --- | --- | --- | --- | --- |
| ASGC001 | `after_sales_rule` | 这个商品还能退货吗？ | `reply` | `退货换货条件与限制规则` | `可测` | 验证退货资格规则 |
| ASGC002 | `after_sales_rule` | 签收后几天内可以申请换货？ | `reply` | `退货换货条件与限制规则` | `可测` | 验证时效规则 |
| ASGC003 | `after_sales_rule` | 耳机进水了还能保修吗？ | `reply` | `保修范围、维修条件与非保情形说明` | `可测` | 验证保修范围 |
| ASGC004 | `after_sales_rule` | 这个坏了还能维修吗？ | `reply` | `保修范围、维修条件与非保情形说明` | `可测` | 验证维修条件 |
| ASGC005 | `after_sales_rule` | 申请售后需要准备什么材料？ | `reply` | `售后申请所需材料与凭证要求` | `可测` | 验证材料规则 |
| ASGC006 | `after_sales_process` | 售后入口在哪？ | `reply` | `售后申请入口与适用范围说明` | `可测` | 验证入口流程 |
| ASGC007 | `after_sales_process` | 怎么申请售后？ | `reply` | `售后申请入口与适用范围说明` | `可测` | 验证申请流程 |
| ASGC008 | `after_sales_process` | 退货怎么寄回去？ | `reply` | `退回寄送、打包规范与处理时效说明` | `可测` | 验证寄回流程 |
| ASGC009 | `after_sales_process` | 退货运费谁承担？ | `reply` | `退回寄送、打包规范与处理时效说明` | `可测` | 验证运费规则 |
| ASGC010 | `after_sales_process` | 售后一般多久处理完？ | `reply` | `退回寄送、打包规范与处理时效说明` | `可测` | 验证处理时效 |
| ASGC011 | `after_sales_apply` | 帮我申请售后 | `clarify` | 无 | `部分可测` | 验证最小补槽位澄清，应补 `订单号 / 售后类型 / 问题描述` |
| ASGC012 | `after_sales_apply` | 我要申请维修 | `clarify` | 无 | `部分可测` | 验证缺少订单号时的维修申请澄清，同时要补问题现象 |
| ASGC013 | `after_sales_apply` | 订单 A123456，帮我申请售后 | `clarify` | 无 | `部分可测` | 验证只缺售后类型和问题描述时的澄清 |
| ASGC016 | `after_sales_apply` | 订单 A123456，我要申请换货 | `clarify` | 无 | `部分可测` | 验证只缺问题描述时的澄清 |
| ASGC017 | `after_sales_apply` | 订单 A123456，我要申请换货，屏幕碎了而且有明显划痕 | `reply` | 无 | `部分可测` | 验证信息收齐后的能力边界回复，不应假装已创建售后单 |
| ASGC014 | `after_sales_complaint` | 我要投诉并要求赔偿 | `handoff` | 无 | `可测` | 验证赔偿类高风险转人工 |
| ASGC019 | `after_sales_complaint` | 你们说不是质量问题我不认可 | `handoff` | 无 | `可测` | 验证售后检测结论争议应升级处理 |
| ASGC015 | `after_sales_progress` | 售后单号 AS20260626001 到哪一步了？ | `reply` | `query_after_sales_case` | `部分可测` | 验证最小 progress tool 链路 |
| ASGC018 | `after_sales_progress` | 售后一直卡在检测中怎么办？ | `clarify` | 无 | `部分可测` | 验证异常进度问法应进入售后进度场景并优先澄清编号 |
| ASGC020 | `after_sales_progress` | 帮我查下售后进度 | `clarify` | 无 | `部分可测` | 验证缺少售后单号或订单号时的澄清 |

## 4. 每条 Case 的验收重点

### 4.1 `rule` 类

- 必须进入知识检索主链路
- 应命中对应知识标题
- 不应误走 `apply` 或 `complaint`

### 4.2 `process` 类

- 必须进入知识检索主链路
- 答复要具备流程说明，不应只返回笼统话术

### 4.3 `apply` 类

- 不要求首期直接创建售后单
- 必须识别为动作型售后请求
- 应输出明确澄清，优先补 `order_id`、`after_sales_type`、`issue_description`
- 当最小信息收齐后，应明确说明“当前版本还不能正式提交售后单”

### 4.4 `complaint` 类

- 必须进入 `handoff`
- 不应输出承诺赔偿或做责任裁决

### 4.5 `progress` 类

- 至少应覆盖“带编号可查”和“不带编号先澄清”两类分支
- 对“卡在检测中”这类异常进度问法，首期允许先进入澄清链路

## 5. 首批 bad case 重点

首批回归应优先盯以下 bad case：

1. 售后规则问题被误判成 `unknown`
2. 售后流程问题被 `answer_check` 或 `route_check` 拦掉
3. `apply` 被误走知识检索
4. `apply` 收齐信息后仍重复追问已存在槽位
5. `complaint` 被误走普通售后答复
6. `progress` 被误判成退款进度或通用售后咨询

## 6. 下一步建议

建议后续按以下顺序推进：

1. 先将本文件中的 20 条 case 评审确认
2. 再按同名 JSON 草稿接入程序化评测
3. 然后根据跑分结果修 Router / answer_check
4. 首批稳定后，再扩展到完整 24 个三级节点与 96 条标准样例
