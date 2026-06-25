from __future__ import annotations

from typing import cast

from app.services.agents.llm_router import route_with_llm
from app.services.agents.state import AgentState
from app.services.query_rewrite import (
    IntentType,
    align_intent_with_scenario,
    detect_confidence,
    detect_intent,
    detect_scenario,
    looks_like_account_order_list_query,
)


def route_query(state: AgentState) -> AgentState:
    message = state.get("normalized_query") or state["request"].message
    persisted_state = dict(state.get("persisted_state") or {})
    resolved_facts = dict(state.get("resolved_facts") or {})
    intent, category_hint = detect_intent(message)
    scenario = detect_scenario(intent, message)
    if _should_prioritize_complaint(message):
        scenario = "complaint_escalation"
    elif _should_prioritize_account_order_list(message, resolved_facts):
        scenario = "account_order_list_lookup"
    elif _should_prioritize_refund(message, resolved_facts):
        scenario = "refund_progress"
        intent = "policy"
        category_hint = "policy"
    intent, category_hint = align_intent_with_scenario(intent, category_hint, scenario)
    llm_route = route_with_llm(
        state,
        intent=intent,
        scenario=scenario,
        category_hint=category_hint,
    )
    if llm_route is not None:
        intent = cast(IntentType, llm_route["intent"])
        scenario = str(llm_route["scenario"])
        category_hint = llm_route["category_hint"] if isinstance(llm_route["category_hint"], str) else None
        confidence = float(llm_route["intent_confidence"])
        decision_reason = str(llm_route["decision_reason"])
    else:
        inherited = _inherit_route_from_context(
            state,
            intent=intent,
            scenario=scenario,
            persisted_state=persisted_state,
        )
        if inherited is not None:
            intent, scenario = inherited
            confidence = max(detect_confidence(intent, scenario), 0.72)
            decision_reason = f"当前消息属于补充信息，沿用上一轮 {scenario} 场景。"
        else:
            confidence = detect_confidence(intent, scenario)
            decision_reason = _build_route_reason(
                message,
                intent=intent,
                scenario=scenario,
                resolved_facts=resolved_facts,
            )

    return {
        "intent": intent,
        "scenario": scenario,
        "intent_confidence": confidence,
        "category_hint": category_hint,
        "decision_reason": decision_reason,
    }


def _inherit_route_from_context(
    state: AgentState,
    *,
    intent: IntentType,
    scenario: str,
    persisted_state: dict[str, object],
) -> tuple[IntentType, str] | None:
    message = str(state.get("normalized_query") or state["request"].message)
    resolved_facts = dict(state.get("resolved_facts") or {})
    persisted_scenario = str(persisted_state.get("scenario") or "").strip()
    if not persisted_scenario:
        return None
    if scenario != "unknown_qa":
        return None

    has_missing_slots = bool(persisted_state.get("missing_slots"))
    conversation_stage = str(state.get("conversation_stage") or "")
    if conversation_stage not in {"clarifying", "resolving"}:
        return None
    if not has_missing_slots and not _looks_like_followup_message(message, resolved_facts):
        return None

    persisted_intent = str(persisted_state.get("intent") or "").strip()
    if intent != "unknown":
        return intent, persisted_scenario
    if persisted_intent in {"product", "policy", "campaign", "sop", "transaction", "unknown"}:
        return cast(IntentType, persisted_intent), persisted_scenario
    return "unknown", persisted_scenario


def _should_prioritize_refund(message: str, resolved_facts: dict[str, object]) -> bool:
    if resolved_facts.get("refund_id"):
        return True
    refund_keywords = ("退款单号", "退款到哪", "退款状态", "退款进度", "退款到哪一步")
    return any(keyword in message for keyword in refund_keywords)


def _should_prioritize_complaint(message: str) -> bool:
    complaint_keywords = ("投诉", "赔偿", "升级处理", "我要举报", "我要投诉")
    return any(keyword in message for keyword in complaint_keywords)


def _should_prioritize_account_order_list(
    message: str, resolved_facts: dict[str, object]
) -> bool:
    if any(resolved_facts.get(key) for key in ("order_id", "tracking_no", "refund_id")):
        return False
    return looks_like_account_order_list_query(message)


def _looks_like_followup_message(message: str, resolved_facts: dict[str, object]) -> bool:
    if any(
        resolved_facts.get(key)
        for key in ("order_id", "refund_id", "tracking_no", "phone_suffix", "after_sales_type")
    ):
        return True

    normalized = message.strip().lower()
    if normalized in {
        "是",
        "是的",
        "对",
        "对的",
        "好的",
        "好",
        "嗯",
        "有",
        "没有",
        "就这个",
    }:
        return True

    followup_keywords = (
        "订单号",
        "退款单号",
        "售后单号",
        "物流单号",
        "快递单号",
        "运单号",
        "手机号后四位",
        "尾号",
        "后四位",
    )
    return any(keyword in message for keyword in followup_keywords)


def _build_route_reason(
    message: str,
    *,
    intent: IntentType,
    scenario: str,
    resolved_facts: dict[str, object],
) -> str:
    if scenario == "account_order_list_lookup":
        reasons: list[str] = ["命中订单主题"]
        if any(keyword in message for keyword in ("哪些", "全部", "所有", "列表")):
            reasons.append("包含列表型表达")
        if any(keyword in message for keyword in ("我账号", "账号下", "名下")):
            reasons.append("包含账号范围表达")
        if any(keyword in message for keyword in ("未签收", "待签收")):
            reasons.append("包含订单状态约束")
        return f"识别为交易服务请求，路由到 {scenario} 场景；依据：{'、'.join(reasons)}。"

    if scenario == "order_tracking":
        reasons: list[str] = ["命中订单主题"]
        if any(keyword in message for keyword in ("物流", "快递", "到哪", "走哪里")):
            reasons.append("包含轨迹查询表达")
        if resolved_facts.get("order_id") or resolved_facts.get("tracking_no"):
            reasons.append("已识别订单或运单槽位")
        return f"识别为交易服务请求，路由到 {scenario} 场景；依据：{'、'.join(reasons)}。"

    if scenario == "refund_progress":
        reasons: list[str] = ["命中退款主题"]
        if any(keyword in message for keyword in ("退款状态", "退款进度", "退款到哪", "退款到哪一步")):
            reasons.append("包含进度查询表达")
        if resolved_facts.get("refund_id"):
            reasons.append("已识别退款单号")
        return f"识别为交易服务请求，路由到 {scenario} 场景；依据：{'、'.join(reasons)}。"

    if scenario == "complaint_escalation":
        return f"识别为高风险诉求，路由到 {scenario} 场景；依据：命中投诉或赔付类表达。"

    if scenario == "after_sales_apply":
        return f"识别为售后申请请求，路由到 {scenario} 场景；依据：命中售后、退换货等流程表达。"

    if intent == "campaign":
        return f"识别为活动优惠咨询，路由到 {scenario} 场景；依据：命中优惠券、折扣、积分等关键词。"

    if intent == "policy":
        return f"识别为规则政策咨询，路由到 {scenario} 场景；依据：命中退款、保修、发票或运费关键词。"

    if intent == "product":
        return f"识别为商品咨询，路由到 {scenario} 场景；依据：命中商品参数、材质或兼容性关键词。"

    if intent == "sop":
        return f"识别为流程咨询，路由到 {scenario} 场景；依据：命中售后、客服或人工处理表达。"

    return f"根据当前消息路由到 {scenario} 场景。"
