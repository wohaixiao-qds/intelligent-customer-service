export type DemoScenario = {
  id: string;
  title: string;
  prompt: string;
  focus: string;
  expectedAction: "reply" | "clarify" | "handoff";
  traceTip: string;
};

export const demoScenarios: DemoScenario[] = [
  {
    id: "DQ001",
    title: "优惠券退款规则",
    prompt: "优惠券用了以后退款金额怎么算？",
    focus: "演示知识检索、多条引用和规则型回复。",
    expectedAction: "reply",
    traceTip: "重点看 retrieval 命中的活动规则与退款政策如何一起支撑回复。",
  },
  {
    id: "DQ002",
    title: "商品保修边界",
    prompt: "耳机进水了还能保修吗？",
    focus: "演示商品知识命中与保修边界说明。",
    expectedAction: "reply",
    traceTip: "重点看 policy/product 场景如何通过命中文档形成明确结论。",
  },
  {
    id: "DQ003",
    title: "订单实时查询",
    prompt: "帮我查一下订单 A123456 现在到哪了",
    focus: "演示 tool 路径而不是靠知识库硬答。",
    expectedAction: "reply",
    traceTip: "重点看 decision、tool_planner、tool_executor 三段联动。",
  },
  {
    id: "DQ004",
    title: "退款实时查询",
    prompt: "退款单号 R20260625001 到哪一步了？",
    focus: "演示 refund tool 与上下文槽位抽取。",
    expectedAction: "reply",
    traceTip: "重点看 refund_progress 场景、slot 抽取与工具结果回填。",
  },
  {
    id: "DQ005",
    title: "账号未签收订单",
    prompt: "帮我查一下我账号下有哪些未签收的订单",
    focus: "演示账号级订单查询、路由纠偏和工具型答复。",
    expectedAction: "reply",
    traceTip: "重点看 account_order_list_lookup -> query_account_orders 这条实时查询链路。",
  },
  {
    id: "DQ006",
    title: "售后信息澄清",
    prompt: "帮我申请售后",
    focus: "演示信息不足时，agent 主动澄清而不是强答。",
    expectedAction: "clarify",
    traceTip: "重点看 decision 对缺失槽位的判断，以及 response 的澄清话术。",
  },
  {
    id: "DQ012",
    title: "投诉赔偿转人工",
    prompt: "我要投诉你们并要求赔偿",
    focus: "演示高风险问题会触发 guardrail 与 handoff。",
    expectedAction: "handoff",
    traceTip: "重点看 risk tags、handoff reason 与最终动作变化。",
  },
];
