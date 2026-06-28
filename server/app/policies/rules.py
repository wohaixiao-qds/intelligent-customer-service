from __future__ import annotations

from typing import Any

AGENT_POLICY_VERSION = "2026-06-24.v1"
MAX_AGENT_LOOP_COUNT = 3
EVIDENCE_MIN_CONFIDENCE = 0.5
HIGH_CONFIDENCE_THRESHOLD = 0.8
RETRIEVAL_CONFLICT_DELTA_THRESHOLD = 0.05
RETRIEVAL_CONFLICT_CONFIDENCE_PENALTY = 0.1
ANSWER_ALIGNMENT_SIMILARITY_THRESHOLD = 0.6
DEFAULT_TOOL_TIMEOUT_MS = 3000
DEFAULT_TOOL_MAX_RETRIES = 1

INTENT_RULES: list[dict[str, Any]] = [
    {
        "intent": "campaign",
        "category": "campaign",
        "keywords": (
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
            "直播间",
            "企业采购",
        ),
    },
    {
        "intent": "policy",
        "category": "policy",
        "keywords": ("退货", "退款", "保修", "发票", "运费"),
    },
    {
        "intent": "product",
        "category": "product",
        "keywords": ("耳机", "商品", "参数", "材质", "兼容", "适合", "尺寸"),
    },
    {
        "intent": "sop",
        "category": "sop",
        "keywords": (
            "售后",
            "流程",
            "联系客服",
            "人工客服",
            "售后入口",
            "寄回",
            "打包",
            "材料",
            "凭证",
        ),
    },
]

SCENARIO_RULES: list[dict[str, Any]] = [
    {
        "scenario": "complaint_escalation",
        "keywords": ("投诉", "赔偿", "人工处理", "升级处理"),
        "confidence": 0.82,
    },
    {
        "scenario": "account_order_list_lookup",
        "keywords": (
            "未签收的订单",
            "待签收的订单",
            "有哪些未签收",
            "账号下有哪些订单",
            "账号下有哪些未签收",
            "我账号下有哪些未签收",
        ),
        "confidence": 0.84,
    },
    {
        "scenario": "refund_progress",
        "keywords": ("退款进度", "退款到哪", "退款状态", "退款到哪一步", "退款单号"),
        "confidence": 0.82,
    },
    {
        "scenario": "order_tracking",
        "keywords": (
            "物流",
            "快递",
            "到哪",
            "走哪里",
            "催派",
            "未签收",
            "待签收",
            "签收",
            "订单状态",
            "查订单",
            "查询订单",
        ),
        "confidence": 0.82,
    },
    {
        "scenario": "after_sales_apply",
        "keywords": (
            "我要退货",
            "我要换货",
            "我要维修",
            "帮我申请售后",
            "帮我退货",
            "帮我换货",
            "帮我维修",
            "退货申请",
            "换货申请",
            "维修申请",
        ),
        "confidence": 0.82,
    },
    {
        "scenario": "after_sales_progress",
        "keywords": (
            "售后单号",
            "售后进度",
            "售后到哪一步了",
            "处理到哪一步了",
            "维修进度",
            "换货进度",
        ),
        "confidence": 0.84,
    },
]

DEFAULT_INTENT_CONFIDENCE = 0.85
DEFAULT_UNKNOWN_CONFIDENCE = 0.35

ROUTER_POLICY: dict[str, Any] = {
    "after_sales": {
        "domain": "after_sales",
        "llm_primary": True,
        "allowed_intents": ["policy", "sop", "unknown"],
        "allowed_scenarios": [
            "after_sales_apply",
            "after_sales_progress",
            "complaint_escalation",
            "sop_qa",
            "policy_qa",
            "unknown_qa",
        ],
        "default_category_hint": "after_sales",
        "fallback_scenario": "unknown_qa",
        "fallback_intent": "unknown",
        "clarify_confidence_threshold": 0.65,
        "high_risk_scenarios": ["complaint_escalation"],
        "high_risk_min_confidence": 0.75,
        "recovery_actions": {
            "parse_error": "retry_compact_prompt",
            "provider_error": "retry_compact_prompt",
            "invalid_output": "retry_compact_prompt",
            "low_confidence": "clarify_ready",
        },
    },
    "transaction": {
        "domain": "transaction",
        "llm_primary": False,
        "allowed_intents": ["transaction", "unknown"],
        "allowed_scenarios": [
            "order_tracking",
            "account_order_list_lookup",
            "refund_progress",
        ],
        "default_category_hint": "transaction",
        "fallback_scenario": "order_tracking",
        "fallback_intent": "transaction",
        "clarify_confidence_threshold": 0.0,
        "high_risk_scenarios": [],
        "high_risk_min_confidence": 0.0,
        "recovery_actions": {
            "parse_error": "fallback_rule",
            "provider_error": "fallback_rule",
            "invalid_output": "fallback_rule",
        },
    },
}

SCENARIO_POLICIES: dict[str, dict[str, Any]] = {
    "complaint_escalation": {
        "force_action": "handoff",
        "response_mode": "direct_response",
        "reason": "投诉升级场景优先转人工处理。",
    },
    "account_order_list_lookup": {
        "required_any_slots": ("account_user_id", "phone_suffix"),
        "clarify_missing_slots": ["phone_suffix"],
        "clarify_reason": "账号维度订单查询需要登录账号或手机号后四位。",
        "tool_enabled": True,
        "tool_reason": "账号维度订单列表属于实时查询场景，应优先调用订单列表工具。",
        "tool_outcomes": {
            "success": {
                "next_action": "reply",
                "response_mode": "direct_response",
                "reason": "已拿到账户维度订单列表，可直接回复用户。",
            },
            "empty": {
                "next_action": "reply",
                "response_mode": "direct_response",
                "reason": "当前没有查到未签收订单，可直接回复用户。",
            },
            "failed": {
                "next_action": "handoff",
                "response_mode": "direct_response",
                "reason": "订单列表工具调用失败，建议转人工跟进。",
            },
        },
    },
    "order_tracking": {
        "required_any_slots": ("order_id", "tracking_no", "phone_suffix"),
        "clarify_missing_slots": ["order_id"],
        "clarify_reason": "订单查询缺少必要槽位，需要先澄清订单号或物流单号。",
        "tool_enabled": True,
        "tool_reason": "订单轨迹属于实时查询场景，应优先调用物流工具。",
        "tool_outcomes": {
            "success": {
                "next_action": "reply",
                "response_mode": "direct_response",
                "reason": "已拿到实时物流结果，可直接回复用户。",
            },
            "empty": {
                "next_action": "clarify",
                "response_mode": "direct_response",
                "missing_slots": ["order_id"],
                "reason": "未查到对应订单，请补充更准确的订单信息。",
            },
            "failed": {
                "next_action": "handoff",
                "response_mode": "direct_response",
                "reason": "物流工具调用失败，建议转人工跟进。",
            },
        },
    },
    "refund_progress": {
        "required_any_slots": ("refund_id", "order_id"),
        "clarify_missing_slots": ["refund_id"],
        "clarify_reason": "退款进度查询缺少退款单号或订单号。",
        "tool_enabled": True,
        "tool_reason": "退款进度属于实时查询场景，应优先调用退款工具。",
        "tool_outcomes": {
            "success": {
                "next_action": "reply",
                "response_mode": "direct_response",
                "reason": "已拿到退款进度，可直接回复用户。",
            },
            "failed": {
                "next_action": "handoff",
                "response_mode": "direct_response",
                "reason": "退款工具调用失败，建议转人工确认。",
            },
        },
    },
    "after_sales_apply": {
        "required_all_slots": ("order_id", "after_sales_type", "issue_description"),
        "clarify_missing_slots": ["order_id", "after_sales_type", "issue_description"],
        "clarify_reason": "售后申请场景需要先确认订单、售后类型和问题描述。",
    },
    "after_sales_progress": {
        "required_any_slots": ("after_sales_case_id", "order_id"),
        "clarify_missing_slots": ["after_sales_case_id"],
        "clarify_reason": "售后进度查询需要售后单号或订单号。",
        "tool_enabled": True,
        "tool_reason": "售后进度属于实时查询场景，应优先调用售后进度工具。",
        "tool_outcomes": {
            "success": {
                "next_action": "reply",
                "response_mode": "direct_response",
                "reason": "已拿到售后进度，可直接回复用户。",
            },
            "failed": {
                "next_action": "handoff",
                "response_mode": "direct_response",
                "reason": "售后进度工具调用失败，建议转人工确认。",
            },
        },
    },
}

DEFAULT_DECISION_POLICY: dict[str, Any] = {
    "next_action": "clarify",
    "response_mode": "direct_response",
    "reason": "当前问题暂未识别出明确场景，优先澄清诉求，避免答非所问。",
}

KNOWLEDGE_DECISION_POLICY: dict[str, Any] = {
    "next_action": "reply",
    "response_mode": "retrieval",
    "reason": "当前问题属于明确知识问答场景，进入检索流程。",
}

RUNTIME_POLICY: dict[str, Any] = {
    "max_agent_loop_count": MAX_AGENT_LOOP_COUNT,
    "default_tool_timeout_ms": DEFAULT_TOOL_TIMEOUT_MS,
    "default_tool_max_retries": DEFAULT_TOOL_MAX_RETRIES,
    "fallback_actions": {
        "loop_exceeded": {
            "next_action": "handoff",
            "response_mode": "direct_response",
            "reason": "内部循环超过上限，转人工兜底。",
        },
        "tool_timeout": {
            "next_action": "handoff",
            "response_mode": "direct_response",
            "reason": "工具调用超时，转人工继续处理。",
        },
        "tool_failed": {
            "next_action": "handoff",
            "response_mode": "direct_response",
            "reason": "工具调用失败，转人工继续处理。",
        },
        "tool_empty": {
            "next_action": "clarify",
            "response_mode": "direct_response",
            "reason": "工具未返回有效结果，需要补充更多信息。",
        },
    },
}

EVIDENCE_POLICY: dict[str, Any] = {
    "min_confidence": EVIDENCE_MIN_CONFIDENCE,
    "no_hit_reason": "当前没有检索到证据，改为澄清。",
    "low_confidence_reason": "检索证据置信度过低，避免强答，改为澄清。",
    "conflict_reason": "当前命中的知识存在接近候选，避免答非所问，优先澄清。",
    "single_hit_reason": "当前仅命中单条中等置信证据，支撑不足，优先澄清。",
}

CONFIDENCE_POLICY: dict[str, Any] = {
    "low_threshold": EVIDENCE_MIN_CONFIDENCE,
    "high_threshold": HIGH_CONFIDENCE_THRESHOLD,
}

GUARDRAIL_RULES: list[dict[str, Any]] = [
    {
        "tag": "sensitive_after_sales",
        "keywords": ("赔偿", "投诉", "假一赔十", "违法"),
        "answer_template": "guardrail_sensitive_after_sales",
        "forced_action": "handoff",
        "risk_level": "high",
        "max_confidence": 0.45,
    }
]
