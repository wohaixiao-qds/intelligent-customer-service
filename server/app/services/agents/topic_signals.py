from __future__ import annotations

import re
from collections.abc import Iterable

_TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "order": (
        "订单号",
        "物流",
        "快递",
        "签收",
        "未签收",
        "待签收",
        "催派",
        "订单状态",
        "查订单",
        "查询订单",
        "到哪",
        "走哪里",
    ),
    "refund": (
        "退款",
        "退款单",
        "退款状态",
        "退款进度",
        "退款到哪",
        "退款到哪一步",
        "退货退款",
    ),
    "campaign": (
        "优惠券",
        "活动",
        "满减",
        "折扣",
        "赠品",
        "积分",
        "新客",
        "首单",
        "定金",
        "尾款",
        "预售",
    ),
    "after_sales": (
        "售后",
        "退货",
        "换货",
        "维修",
        "售后单号",
        "售后进度",
        "维修进度",
        "换货进度",
        "能修吗",
        "能维修吗",
        "修吗",
        "进水",
        "受潮",
        "坏了",
        "故障",
        "退货申请",
        "换货申请",
        "申请售后",
        "材料",
        "凭证",
        "寄回",
        "打包",
        "入口",
        "流程",
        "时效",
    ),
    "complaint": (
        "投诉",
        "赔偿",
        "举报",
        "升级处理",
        "人工处理",
    ),
    "policy": (
        "发票",
        "运费",
        "保修",
    ),
    "product": (
        "耳机",
        "蓝牙耳机",
        "商品",
        "参数",
        "材质",
        "兼容",
        "适合",
        "尺寸",
    ),
}

_SCENARIO_TOPIC_MAP = {
    "account_order_list_lookup": "order",
    "order_tracking": "order",
    "refund_progress": "refund",
    "campaign_qa": "campaign",
    "after_sales_apply": "after_sales",
    "after_sales_progress": "after_sales",
    "complaint_escalation": "complaint",
    "policy_qa": "policy",
    "product_qa": "product",
    "sop_qa": "after_sales",
}

_MULTI_INTENT_CONNECTORS = ("顺便", "另外", "再帮我", "再帮忙", "同时", "还有", "并且", "顺带")
_CLAUSE_SPLIT_PATTERN = re.compile(r"[，,；;。]\s*")
_AFTER_SALES_POLICY_CUES = (
    "还能",
    "可以吗",
    "能不能",
    "是否",
    "条件",
    "规则",
    "谁承担",
    "几天内",
    "材料",
    "凭证",
    "保修",
    "需要准备什么",
    "要准备什么",
    "要提供哪些",
)
_AFTER_SALES_DISPUTE_CUES = ("不认可", "拒保", "争议", "复核", "复检")
_AFTER_SALES_DISPUTE_CONTEXT = ("质量问题", "检测结果", "检测", "保修", "售后", "维修")


def detect_query_topics(
    message: str,
    *,
    resolved_facts: dict[str, object] | None = None,
) -> list[str]:
    topics = _detect_topics_from_text(message)
    facts = resolved_facts or {}

    if any(bool(facts.get(key)) for key in ("order_id", "tracking_no", "phone_suffix")):
        _append_unique(topics, "order")
    if bool(facts.get("refund_id")):
        _append_unique(topics, "refund")
    if any(bool(facts.get(key)) for key in ("after_sales_type", "after_sales_case_id")):
        _append_unique(topics, "after_sales")
    if _looks_like_after_sales_policy_query(message, topics):
        _append_unique(topics, "policy")
    if _looks_like_after_sales_dispute_query(message):
        _append_unique(topics, "complaint")

    return topics


def detect_hit_topics(*parts: str | None) -> list[str]:
    joined = " ".join(part for part in parts if part)
    topics = _detect_topics_from_text(joined)
    if "保修" in joined and "after_sales" not in topics:
        _append_unique(topics, "after_sales")
    return topics


def scenario_primary_topic(scenario: str | None) -> str | None:
    if not scenario:
        return None
    return _SCENARIO_TOPIC_MAP.get(scenario)


def detect_capability_gap(message: str, topics: Iterable[str]) -> str | None:
    return None


def detect_multi_intent_query(message: str) -> str | None:
    clauses = _split_clauses(message)
    if len(clauses) < 2:
        return None

    has_connector = any(connector in message for connector in _MULTI_INTENT_CONNECTORS)
    clause_topics = [_detect_topics_from_text(clause) for clause in clauses]
    meaningful_topic_clauses = [topics for topics in clause_topics if topics]
    unique_topics = {topic for topics in meaningful_topic_clauses for topic in topics}

    if len(meaningful_topic_clauses) >= 2 and len(unique_topics) >= 2:
        return "当前问题包含多个并列诉求，建议拆开处理或先确认优先级。"

    if has_connector and len(meaningful_topic_clauses) >= 2:
        return "当前问题包含多个并列诉求，建议拆开处理或先确认优先级。"

    return None


def _detect_topics_from_text(text: str) -> list[str]:
    topics: list[str] = []
    for topic, keywords in _TOPIC_KEYWORDS.items():
        if any(keyword in text for keyword in keywords):
            topics.append(topic)
    return topics


def _split_clauses(message: str) -> list[str]:
    normalized = message
    for connector in _MULTI_INTENT_CONNECTORS:
        normalized = normalized.replace(connector, "，")

    return [item.strip() for item in _CLAUSE_SPLIT_PATTERN.split(normalized) if item.strip()]


def _append_unique(items: list[str], value: str) -> None:
    if value not in items:
        items.append(value)


def _looks_like_after_sales_policy_query(message: str, topics: list[str]) -> bool:
    return "after_sales" in topics and any(cue in message for cue in _AFTER_SALES_POLICY_CUES)


def _looks_like_after_sales_dispute_query(message: str) -> bool:
    return any(cue in message for cue in _AFTER_SALES_DISPUTE_CUES) and any(
        cue in message for cue in _AFTER_SALES_DISPUTE_CONTEXT
    )
