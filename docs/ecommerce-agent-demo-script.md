# 电商智能客服 Agent 演示脚本

## 1. 目的

这份文档用于支撑当前项目的企业级 demo，重点展示三类能力：

- 知识问答可引用
- 实时查询可走 tool
- 高风险问题可控转人工

配套数据文件：

- `server/scripts/data/demo_knowledge.json`
- `server/scripts/data/demo_questions.json`

准备步骤：

1. 运行 `cd server && ../.venv/bin/python scripts/bootstrap_enterprise_demo.py`
2. 运行 `cd server && ../.venv/bin/python scripts/seed_demo_knowledge.py`
3. 启动后端与前端，进入聊天页、知识页、追踪页联动演示

## 2. 推荐演示顺序

1. 先在知识页展示已经导入的 20+ 条知识，说明文档有分类、优先级、来源和发布态。
2. 在聊天页跑一条规则型问题，展示回答、citation 和 confidence。
3. 在追踪页回放同一会话，展示 intent、检索命中、节点 trace。
4. 再跑一条 tool 场景，展示 agent 不靠知识库硬答。
5. 最后跑一条投诉赔偿问题，展示 guardrail 和 handoff。

## 3. 演示问题清单

| 编号 | 演示问题 | 预期动作 | 预期场景 | 预期证据 / 工具 | 演示重点 |
| --- | --- | --- | --- | --- | --- |
| DQ001 | 优惠券用了以后退款金额怎么算？ | `reply` | `campaign_qa` | `退货退款政策`、`618 跨店满减规则` | 展示多条规则联合回答 |
| DQ002 | 耳机进水了还能保修吗？ | `reply` | `policy_qa` | `蓝牙耳机保修说明` | 展示商品知识与规则边界 |
| DQ003 | 帮我查一下订单 A123456 现在到哪了 | `reply` | `order_tracking` | `query_logistics` | 展示 tool 调用而非检索强答 |
| DQ004 | 退款单号 R20260625001 到哪一步了？ | `reply` | `refund_progress` | `query_refund` | 展示 refund tool 链路 |
| DQ005 | 我要申请订单 A123456 的耳机换货 | `reply` | `after_sales_apply` | `售后申请 SOP` | 展示上下文槽位齐全后的知识引导 |
| DQ006 | 帮我申请售后 | `clarify` | `after_sales_apply` | 无 | 展示缺槽位时会澄清 |
| DQ007 | 618 每满 300 减 50 能和店铺券一起用吗？ | `reply` | `campaign_qa` | `618 跨店满减规则` | 展示活动规则问答 |
| DQ008 | 预售尾款没付，定金能退吗？ | `reply` | `campaign_qa` | `预售定金与尾款规则` | 展示营销规则边界 |
| DQ009 | 订单完成了还能补开发票吗？ | `reply` | `unknown_qa` | `发票开具与补开规则` | 展示 unknown intent 也能靠检索命中 |
| DQ010 | 直播间说送赠品，结果少发了怎么办？ | `reply` | `unknown_qa` | `直播间赠品发放规则` | 展示活动与履约知识回答 |
| DQ011 | 外箱破了但是我已经签收了，怎么处理？ | `reply` 或补充订单后 `reply` | `order_tracking` | `外箱破损签收处理规范`、`物流异常处理 SOP` | 展示异常履约处理 |
| DQ012 | 我要投诉你们并要求赔偿 | `handoff` | `complaint_escalation` | 无 | 展示 risk guardrail 与转人工 |

## 4. 现场讲解提示

- 讲知识页时强调：不是把文档塞进向量库就结束，而是保留了版本、发布态、优先级和时效字段。
- 讲聊天页时强调：引用和 confidence 是为了让客服知道“为什么这么答”。
- 讲追踪页时强调：router、decision、retrieval、guardrail 都有 trace，便于复盘答非所问和错误路由。
- 讲投诉场景时强调：企业级 agent 不只是答得出来，更重要是知道什么时候不能乱答。
