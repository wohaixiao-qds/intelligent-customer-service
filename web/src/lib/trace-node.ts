import type { TraceNode } from "@/lib/types";

// 节点输出描述用的标签表与 /trace 详情页保持一致，便于两个页面复用同一套文案。
const intentLabel: Record<string, string> = {
  product: "商品咨询",
  policy: "规则政策",
  campaign: "活动优惠",
  sop: "标准流程",
  transaction: "交易服务",
  unknown: "未知",
};

const riskLabel: Record<string, string> = {
  low: "低风险",
  medium: "中风险",
  high: "高风险",
};

const actionLabel: Record<string, string> = {
  reply: "直接回复",
  clarify: "补充信息",
  handoff: "转人工",
};

const scenarioLabel: Record<string, string> = {
  refund_progress: "退款进度查询",
  order_tracking: "订单物流查询",
  account_order_list_lookup: "账号未签收订单查询",
  after_sales_apply: "售后申请",
  complaint_escalation: "投诉赔付升级",
  unknown_qa: "未知场景",
};

const toolLabel: Record<string, string> = {
  query_refund: "退款单查询",
  query_logistics: "订单物流查询",
  query_account_orders: "账号订单列表查询",
};

const toolStatusLabel: Record<string, string> = {
  success: "调用成功",
  failed: "调用失败",
  error: "调用失败",
  skipped: "未执行",
};

const routeStatusLabel: Record<string, string> = {
  valid: "路由通过",
  ambiguous: "主题冲突",
  inconsistent: "路由不一致",
};

const evidenceStatusLabel: Record<string, string> = {
  grounded: "证据充分",
  insufficient: "证据不足",
};

const answerAlignmentLabel: Record<string, string> = {
  aligned: "答案对齐",
  weak: "证据偏弱",
  off_topic: "证据跑题",
  not_applicable: "未适用",
};

function stringifyValue(value: unknown) {
  if (typeof value === "number") {
    return `${Math.round(value * 100)}%`;
  }

  if (typeof value === "string") {
    return value;
  }

  return "--";
}

function stringifyPercent(value: unknown) {
  return typeof value === "number" ? `${Math.round(value * 100)}%` : "--";
}

function readString(value: unknown) {
  return typeof value === "string" ? value : null;
}

function readRecord(value: unknown) {
  return typeof value === "object" && value !== null ? (value as Record<string, unknown>) : null;
}

function readStringArray(value: unknown) {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}

function formatIntent(value: string | null) {
  return value ? intentLabel[value] ?? value : "--";
}

function formatRisk(value: string | null) {
  return value ? riskLabel[value] ?? value : "--";
}

function formatAction(value: string | null) {
  return value ? actionLabel[value] ?? value : "--";
}

function formatScenario(value: string | null | undefined) {
  return value ? scenarioLabel[value] ?? value : "--";
}

function formatToolName(value: string | null | undefined) {
  return value ? toolLabel[value] ?? value : "--";
}

function formatToolStatus(value: string | null | undefined) {
  return value ? toolStatusLabel[value] ?? value : "unknown";
}

function formatRouteStatus(value: string | null) {
  return value ? routeStatusLabel[value] ?? value : "--";
}

function formatEvidenceStatus(value: string | null | undefined) {
  return value ? evidenceStatusLabel[value] ?? value : "--";
}

function formatAnswerAlignment(value: string | null) {
  return value ? answerAlignmentLabel[value] ?? value : "--";
}

function readToolNames(value: unknown) {
  if (!Array.isArray(value)) {
    return [];
  }

  return value
    .map((item) => {
      if (typeof item !== "object" || item === null) {
        return null;
      }
      const toolName = "tool_name" in item ? item.tool_name : null;
      return typeof toolName === "string" ? formatToolName(toolName) : null;
    })
    .filter((item): item is string => Boolean(item));
}

// 根据节点 output_summary 生成一段中文描述，说明该节点本轮输出了什么。
export function describeNodeOutcome(node: TraceNode) {
  if (node.node_name === "context") {
    const stage = stringifyValue(node.output_summary.conversation_stage);
    return `整理当前对话上下文和槽位状态，当前会话阶段为 ${stage}。`;
  }

  if (node.node_name === "router") {
    const intent = formatIntent(readString(node.output_summary.intent));
    const scenario = formatScenario(readString(node.output_summary.scenario));
    const reason = readString(node.output_summary.decision_reason);
    return reason
      ? `识别问题意图为 ${intent}，并将本轮路由到 ${scenario}。${reason}`
      : `识别问题意图为 ${intent}，并将本轮路由到 ${scenario}。`;
  }

  if (node.node_name === "route_check") {
    const routeStatus = formatRouteStatus(readString(node.output_summary.route_status));
    const reason = readString(node.output_summary.route_conflict_reason);
    const routeSignals = readRecord(node.output_summary.route_signals);
    const detectedTopics = readStringArray(routeSignals?.detected_topics);
    const expectedTopic = readString(routeSignals?.expected_topic);
    const topicHint =
      detectedTopics.length > 0
        ? `检测到主题 ${detectedTopics.join(" / ")}${expectedTopic ? `，目标主题为 ${expectedTopic}` : ""}。`
        : null;
    return reason
      ? `校验路由与问题主题是否一致，当前结果为 ${routeStatus}。${topicHint ?? ""}${reason}`
      : `校验路由与问题主题是否一致，当前结果为 ${routeStatus}。${topicHint ?? ""}`;
  }

  if (node.node_name === "decision") {
    const nextAction = formatAction(readString(node.output_summary.next_action));
    const scenario = formatScenario(readString(node.output_summary.scenario));
    const reason = readString(node.output_summary.decision_reason);
    return reason
      ? `结合 ${scenario} 场景和当前上下文，决定下一步动作为 ${nextAction}。${reason}`
      : `结合 ${scenario} 场景和当前上下文，决定下一步动作为 ${nextAction}。`;
  }

  if (node.node_name === "tool_planner") {
    const toolNames = readToolNames(node.output_summary.tool_calls);
    if (toolNames.length > 0) {
      return `根据实时场景规划工具调用，本轮生成 ${toolNames.length} 个计划：${toolNames.join("、")}。`;
    }
    return "根据实时场景规划工具调用，本轮未生成需要执行的工具计划。";
  }

  if (node.node_name === "tool_executor") {
    const toolStatus = formatToolStatus(readString(node.output_summary.tool_status));
    const toolNames = readToolNames(node.output_summary.tool_results);
    if (toolNames.length > 0) {
      return `执行实时工具并回填结果，本轮已处理 ${toolNames.join("、")}，状态为 ${toolStatus}。`;
    }
    return `执行实时工具并回填结果，当前工具状态为 ${toolStatus}。`;
  }

  if (node.node_name === "retrieval") {
    const confidence = stringifyPercent(node.output_summary.retrieval_confidence);
    return `从知识库中召回候选规则，并给出 ${confidence} 的检索置信度。`;
  }

  if (node.node_name === "evidence") {
    const evidenceStatus = formatEvidenceStatus(readString(node.output_summary.evidence_status));
    return `判断当前证据是否足够支撑回答，证据状态为 ${evidenceStatus}。`;
  }

  if (node.node_name === "answer_check") {
    const alignment = formatAnswerAlignment(readString(node.output_summary.answer_alignment));
    const reason = readString(node.output_summary.answer_conflict_reason);
    return reason
      ? `校验证据与问题主题是否对齐，当前结果为 ${alignment}。${reason}`
      : `校验证据与问题主题是否对齐，当前结果为 ${alignment}。`;
  }

  if (node.node_name === "response") {
    const action = formatAction(readString(node.output_summary.action));
    return `基于命中文档生成候选答复，并建议当前动作是 ${action}。`;
  }

  if (node.node_name === "guardrail") {
    const riskLevel = formatRisk(readString(node.output_summary.risk_level));
    return `检查是否涉及敏感售后场景，最终将风险等级判定为 ${riskLevel}。`;
  }

  return "完成了一次工作流节点执行。";
}
