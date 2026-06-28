# 售后知识清单（首批）

## 1. 文档目标

本文档用于定义售后首批知识建设范围，作为 `after_sales_rule` 与 `after_sales_process` 的内容底座。

首批目标不是一次补全所有售后知识，而是优先沉淀最能支撑“售后大部分跑通”的知识文档集合。

## 2. 首批建设范围

首批仅覆盖以下两个二级场景：

- `after_sales_rule`
- `after_sales_process`

首批建议控制在约 5 到 6 篇核心知识文档，先覆盖最高频、最容易被问到、且最适合通过知识检索回答的内容。

## 3. 首批文档清单

### K001 售后申请总入口与适用范围说明

- 建议标题：`售后申请入口与适用范围说明`
- 所属二级场景：`after_sales_process`
- 覆盖三级节点：
  - `application_entry_process`
  - `eligibility_rule`
- 解决的问题：
  - 售后入口在哪
  - 什么情况可以申请售后
  - 哪些售后类型支持在线发起
- 建议内容：
  - 售后入口位置
  - 支持的售后类型
  - 申请前提
  - 不适用场景
  - 联系人工的补充方式

### K002 退货与换货资格规则说明

- 建议标题：`退货换货条件与限制规则`
- 所属二级场景：`after_sales_rule`
- 覆盖三级节点：
  - `eligibility_rule`
  - `time_limit_rule`
- 解决的问题：
  - 还能不能退货
  - 能不能换货
  - 签收后几天内可以申请
  - 哪些情况不支持退换
- 建议内容：
  - 退货适用条件
  - 换货适用条件
  - 申请时效
  - 常见不支持情形
  - 特殊商品说明

### K003 保修范围与维修规则说明

- 建议标题：`保修范围、维修条件与非保情形说明`
- 所属二级场景：`after_sales_rule`
- 覆盖三级节点：
  - `warranty_scope_rule`
  - `time_limit_rule`
- 解决的问题：
  - 进水了还能保修吗
  - 坏了能不能修
  - 保修期多久
  - 哪些情况属于非保
- 建议内容：
  - 保修范围
  - 保修期定义
  - 非保修情形
  - 维修判断原则
  - 需要补充的材料或检测要求

### K004 售后材料与凭证要求说明

- 建议标题：`售后申请所需材料与凭证要求`
- 所属二级场景：`after_sales_rule`、`after_sales_process`
- 覆盖三级节点：
  - `evidence_rule`
  - `material_preparation_process`
- 解决的问题：
  - 申请售后需要准备什么
  - 需要拍什么照片
  - 需不需要发票、序列号、包装
- 建议内容：
  - 不同售后类型所需材料
  - 图片与视频建议
  - 发票/序列号/面单要求
  - 材料不足时的处理方式

### K005 退回物流、打包与处理时效说明

- 建议标题：`退回寄送、打包规范与处理时效说明`
- 所属二级场景：`after_sales_process`
- 覆盖三级节点：
  - `reverse_logistics_process`
  - `completion_timeline_process`
  - `fee_rule`
- 解决的问题：
  - 退货怎么寄回
  - 寄回地址是什么
  - 运费谁承担
  - 一般多久审核、多久退款、多久换货
- 建议内容：
  - 寄回流程
  - 打包要求
  - 运费承担规则
  - 审核/签收/退款/换货的参考时效

### K006 售后进度异常、拒保争议与升级处理说明

- 建议标题：`售后进度异常、拒保争议与升级处理说明`
- 所属二级场景：`after_sales_process`、`after_sales_complaint`
- 覆盖三级节点：
  - `resolution_progress`
  - `quality_dispute_exception`
  - `completion_timeline_process`
- 解决的问题：
  - 为什么一直卡在检测中
  - 为什么一直没结果
  - 说不是质量问题我不认可怎么办
  - 拒保后还能怎么处理
- 建议内容：
  - 常见处理节点解释
  - 超时与卡点的说明口径
  - 检测争议与拒保争议处理原则
  - 需要补充的信息
  - 升级人工的适用条件

## 4. 场景覆盖映射

| 文档编号 | 文档主题 | 二级场景 | 三级节点覆盖 |
| --- | --- | --- | --- |
| K001 | 售后入口与适用范围 | `after_sales_process` | `application_entry_process`、`eligibility_rule` |
| K002 | 退货换货条件 | `after_sales_rule` | `eligibility_rule`、`time_limit_rule` |
| K003 | 保修与维修规则 | `after_sales_rule` | `warranty_scope_rule`、`time_limit_rule` |
| K004 | 材料与凭证要求 | `after_sales_rule`、`after_sales_process` | `evidence_rule`、`material_preparation_process` |
| K005 | 寄回物流与处理时效 | `after_sales_process` | `reverse_logistics_process`、`completion_timeline_process`、`fee_rule` |
| K006 | 进度异常与争议升级 | `after_sales_process`、`after_sales_complaint` | `resolution_progress`、`quality_dispute_exception`、`completion_timeline_process` |

## 5. 为什么先做这 5 篇

这 5 到 6 篇的优先级最高，原因是：

1. 覆盖了 `rule + process + 异常争议` 三类首期最重要的售后问题。
2. 能覆盖大部分高频售后咨询入口。
3. 风险相对低，适合先通过知识检索稳定回答。
4. 能直接支撑首批 eval case 和回归 case。
5. 能给 `apply` 的澄清链路提供规则和流程背景。

## 6. 首批不优先建设的知识主题

首批暂不优先单独建设以下内容：

- 复杂赔偿规则
- 售后争议裁决规则
- 多角色审批流
- 复杂异常场景处置手册
- 深度维修流程说明

原因是这些内容更依赖人工判定、真实系统状态或更复杂的流程，不适合作为“首批最小知识底座”。

## 7. 编写要求

首批售后知识文档建议遵循以下编写要求：

- 标题直接表达用户关心的问题域
- 正文结构尽量固定，便于检索命中
- 每篇文档尽量同时包含“适用条件、限制条件、流程、时效、补充说明”
- 避免口语化和模糊表述
- 避免出现不受控承诺
- 如存在时效或特殊规则，需明确适用范围和例外情况

## 8. 推荐文档结构

每篇知识文档建议采用以下结构：

1. 适用范围
2. 支持条件
3. 不支持条件
4. 操作步骤
5. 所需材料
6. 时效说明
7. 费用说明
8. 特殊情况补充

## 9. 验收标准

首批知识建设完成后，建议至少满足以下标准：

- 6 篇核心知识文档全部可检索
- `after_sales_rule` 与 `after_sales_process` 的核心问题有知识承接
- 每篇文档至少覆盖 1 到 2 个三级节点
- 文档分类、标签、时效字段完整
- 可以支撑首批约 15 条售后 eval case

## 10. 下一步建议

建议按以下顺序继续推进：

1. 先按本清单产出 6 篇售后知识文档草稿
2. 再基于这 6 篇文档补首批约 15 条 eval case
3. 然后修 Router / answer_check，让这些 case 能走到检索
4. 最后再推进 `apply / complaint / progress` 的最小链路实现
