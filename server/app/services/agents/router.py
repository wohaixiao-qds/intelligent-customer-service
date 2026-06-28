from __future__ import annotations

from typing import cast

from app.core.config import settings
from app.services.agents.continuity import build_task_card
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

_AFTER_SALES_LLM_SCENARIOS = {
    "after_sales_apply",
    "after_sales_progress",
    "complaint_escalation",
    "sop_qa",
    "policy_qa",
    "unknown_qa",
}


def route_query(state: AgentState) -> AgentState:
    message = state.get("normalized_query") or state["request"].message
    persisted_state = dict(state.get("persisted_state") or {})
    resolved_facts = dict(state.get("resolved_facts") or {})
    llm_router_enabled = settings.llm_router_enabled
    existing_task_card = dict(state.get("task_card") or {})

    intent, category_hint = detect_intent(message)
    scenario = detect_scenario(intent, message)
    intent, category_hint = align_intent_with_scenario(intent, category_hint, scenario)

    inherited = _inherit_route_from_context(
        state,
        intent=intent,
        scenario=scenario,
        persisted_state=persisted_state,
    )
    if inherited is not None:
        inherited_intent, inherited_scenario = inherited
        inherited_category_hint = _resolve_category_hint_for_scenario(
            inherited_scenario,
            fallback=category_hint,
        )
        return {
            "intent": inherited_intent,
            "scenario": inherited_scenario,
            "intent_confidence": max(detect_confidence(inherited_intent, inherited_scenario), 0.72),
            "category_hint": inherited_category_hint,
            "decision_reason": f"当前消息属于补充信息，沿用上一轮 {inherited_scenario} 场景。",
            "router_policy": {},
            "recovery_path": ["context_inherit"],
            "prompt_versions": dict(state.get("prompt_versions") or {}),
            "skill_metadata": _build_skill_hints(
                scenario=inherited_scenario,
                category_hint=inherited_category_hint,
            ),
            "task_card": build_task_card(
                scenario=inherited_scenario,
                category_hint=inherited_category_hint,
                resolved_facts=resolved_facts,
                missing_slots=list(state.get("missing_slots") or []),
                continuity_mode="task_continue",
                existing=existing_task_card,
            ),
            "continuity_mode": "task_continue",
        }

    baseline_intent, baseline_scenario, baseline_category_hint = _baseline_route(
        message,
        resolved_facts=resolved_facts,
        intent=intent,
        scenario=scenario,
        category_hint=category_hint,
        llm_router_enabled=llm_router_enabled,
    )
    fallback_intent, fallback_scenario, fallback_category_hint = _baseline_route(
        message,
        resolved_facts=resolved_facts,
        intent=intent,
        scenario=scenario,
        category_hint=category_hint,
        llm_router_enabled=False,
    )
    baseline_category_hint = _resolve_category_hint_for_scenario(
        baseline_scenario,
        fallback=baseline_category_hint,
    )
    fallback_category_hint = _resolve_category_hint_for_scenario(
        fallback_scenario,
        fallback=fallback_category_hint,
    )

    if _should_use_after_sales_llm_router(
        scenario=baseline_scenario,
        category_hint=baseline_category_hint,
        resolved_facts=resolved_facts,
    ):
        llm_route = route_with_llm(
            state,
            intent=baseline_intent,
            scenario=baseline_scenario,
            category_hint=baseline_category_hint,
        )
        if llm_route is not None and llm_route.get("route_source") == "llm_primary":
            routed_intent = cast(IntentType, llm_route["intent"])
            routed_scenario = str(llm_route["scenario"])
            routed_category_hint = _resolve_category_hint_for_scenario(
                routed_scenario,
                fallback=(
                    llm_route["category_hint"]
                    if isinstance(llm_route.get("category_hint"), str)
                    else baseline_category_hint
                ),
            )
            recovery_path = list(llm_route.get("recovery_path") or ["llm_primary"])
            recovery_action = llm_route.get("recovery_action")
            recovery_reason = llm_route.get("recovery_reason")
            decision_reason = str(llm_route["decision_reason"])
            route_source = (
                str(llm_route.get("route_source"))
                if llm_route.get("route_source") is not None
                else None
            )
            route_stage = (
                str(llm_route.get("route_stage"))
                if llm_route.get("route_stage") is not None
                else None
            )
            route_status = str(llm_route.get("route_status") or "valid")
            route_conflict_reason = (
                str(llm_route.get("route_conflict_reason"))
                if llm_route.get("route_conflict_reason") is not None
                else None
            )
            if recovery_action and str(recovery_action) not in recovery_path:
                recovery_path.append(str(recovery_action))
                if recovery_reason:
                    decision_reason = f"{decision_reason} 恢复标记：{recovery_reason}。"
            elif recovery_action and recovery_reason:
                decision_reason = f"{decision_reason} 恢复标记：{recovery_reason}。"
            return {
                "intent": routed_intent,
                "scenario": routed_scenario,
                "intent_confidence": float(llm_route["intent_confidence"]),
                "category_hint": routed_category_hint,
                "decision_reason": decision_reason,
                "route_source": route_source,
                "route_stage": route_stage,
                "recovery_reason": (
                    str(recovery_reason) if recovery_reason is not None else None
                ),
                "router_policy": dict(llm_route.get("router_policy") or {}),
                "recovery_path": recovery_path,
                "route_status": route_status,
                "route_conflict_reason": route_conflict_reason,
                "prompt_versions": dict(llm_route.get("prompt_versions") or {}),
                "skill_metadata": _build_skill_hints(
                    scenario=routed_scenario,
                    category_hint=routed_category_hint,
                ),
                "task_card": build_task_card(
                    scenario=routed_scenario,
                    category_hint=routed_category_hint,
                    resolved_facts=resolved_facts,
                    missing_slots=list(state.get("missing_slots") or []),
                    continuity_mode="new_task",
                    existing=existing_task_card,
                ),
                "continuity_mode": "new_task",
            }

        recovery_reason = None if llm_route is None else llm_route.get("recovery_reason")
        decision_reason = _build_route_reason(
            message,
            intent=fallback_intent,
            scenario=fallback_scenario,
            category_hint=fallback_category_hint,
            resolved_facts=resolved_facts,
        )
        if recovery_reason:
            decision_reason = f"{decision_reason} LLM 路由恢复为规则兜底，原因：{recovery_reason}。"
        return {
            "intent": fallback_intent,
            "scenario": fallback_scenario,
            "intent_confidence": detect_confidence(fallback_intent, fallback_scenario),
            "category_hint": fallback_category_hint,
            "decision_reason": decision_reason,
            "route_source": None if llm_route is None else str(llm_route.get("route_source") or "rule_fallback"),
            "route_stage": None if llm_route is None else str(llm_route.get("route_stage") or ""),
            "recovery_reason": None if recovery_reason is None else str(recovery_reason),
            "router_policy": {} if llm_route is None else dict(llm_route.get("router_policy") or {}),
            "recovery_path": (
                ["llm_primary", "fallback_rule"]
                if llm_route is None
                else list(llm_route.get("recovery_path") or ["llm_primary", "fallback_rule"])
            ),
            "route_status": (
                "valid"
                if llm_route is None
                else str(llm_route.get("route_status") or "valid")
            ),
            "route_conflict_reason": (
                None
                if llm_route is None or llm_route.get("route_conflict_reason") is None
                else str(llm_route.get("route_conflict_reason"))
            ),
            "prompt_versions": {} if llm_route is None else dict(llm_route.get("prompt_versions") or {}),
            "skill_metadata": _build_skill_hints(
                scenario=fallback_scenario,
                category_hint=fallback_category_hint,
            ),
            "task_card": build_task_card(
                scenario=fallback_scenario,
                category_hint=fallback_category_hint,
                resolved_facts=resolved_facts,
                missing_slots=list(state.get("missing_slots") or []),
                continuity_mode="new_task",
                existing=existing_task_card,
            ),
            "continuity_mode": "new_task",
        }

    return {
        "intent": baseline_intent,
        "scenario": baseline_scenario,
        "intent_confidence": detect_confidence(baseline_intent, baseline_scenario),
        "category_hint": baseline_category_hint,
        "decision_reason": _build_route_reason(
            message,
            intent=baseline_intent,
            scenario=baseline_scenario,
            category_hint=baseline_category_hint,
            resolved_facts=resolved_facts,
        ),
        "route_source": "rule_primary",
        "route_stage": "rule_only",
        "recovery_reason": None,
        "router_policy": {},
        "recovery_path": ["rule_primary"],
        "prompt_versions": dict(state.get("prompt_versions") or {}),
        "skill_metadata": _build_skill_hints(
            scenario=baseline_scenario,
            category_hint=baseline_category_hint,
        ),
        "task_card": build_task_card(
            scenario=baseline_scenario,
            category_hint=baseline_category_hint,
            resolved_facts=resolved_facts,
            missing_slots=list(state.get("missing_slots") or []),
            continuity_mode="new_task",
            existing=existing_task_card,
        ),
        "continuity_mode": "new_task",
    }


def _baseline_route(
    message: str,
    *,
    resolved_facts: dict[str, object],
    intent: IntentType,
    scenario: str,
    category_hint: str | None,
    llm_router_enabled: bool,
) -> tuple[IntentType, str, str | None]:
    if _looks_like_explicit_complaint(message):
        return "policy", "complaint_escalation", "after_sales" if _looks_like_after_sales_domain(message, resolved_facts) else category_hint
    if _should_prioritize_account_order_list(message, resolved_facts):
        return "transaction", "account_order_list_lookup", None
    if _should_prioritize_refund(message, resolved_facts):
        return "transaction", "refund_progress", None
    if _looks_like_after_sales_domain(message, resolved_facts):
        return _infer_after_sales_baseline_route(
            message,
            resolved_facts=resolved_facts,
            llm_router_enabled=llm_router_enabled,
        )
    return intent, scenario, category_hint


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


def _should_use_after_sales_llm_router(
    *,
    scenario: str,
    category_hint: str | None,
    resolved_facts: dict[str, object],
) -> bool:
    if scenario in _AFTER_SALES_LLM_SCENARIOS:
        return True
    if category_hint == "after_sales":
        return True
    return _looks_like_after_sales_domain("", resolved_facts)


def _should_prioritize_refund(message: str, resolved_facts: dict[str, object]) -> bool:
    if resolved_facts.get("refund_id"):
        return True
    refund_keywords = ("退款单号", "退款到哪", "退款状态", "退款进度", "退款到哪一步")
    return any(keyword in message for keyword in refund_keywords)


def _should_prioritize_account_order_list(
    message: str, resolved_facts: dict[str, object]
) -> bool:
    if any(resolved_facts.get(key) for key in ("order_id", "tracking_no", "refund_id")):
        return False
    return looks_like_account_order_list_query(message)


def _looks_like_after_sales_domain(message: str, resolved_facts: dict[str, object]) -> bool:
    if any(
        resolved_facts.get(key)
        for key in ("after_sales_case_id", "after_sales_type")
    ):
        return True
    if _looks_like_after_sales_dispute(message):
        return True
    after_sales_keywords = (
        "售后",
        "退货",
        "换货",
        "维修",
        "补发",
        "补件",
        "保修",
        "寄回",
        "检测",
        "拒保",
    )
    return any(keyword in message for keyword in after_sales_keywords)


def _infer_after_sales_baseline_route(
    message: str,
    *,
    resolved_facts: dict[str, object],
    llm_router_enabled: bool,
) -> tuple[IntentType, str, str | None]:
    if _looks_like_explicit_complaint(message):
        return "policy", "complaint_escalation", "after_sales"

    if resolved_facts.get("after_sales_case_id"):
        return "sop", "after_sales_progress", "after_sales"

    if llm_router_enabled:
        return "unknown", "unknown_qa", "after_sales"

    if _looks_like_after_sales_dispute(message):
        return "policy", "complaint_escalation", "after_sales"

    has_progress_cue = any(
        keyword in message
        for keyword in (
            "进度",
            "到哪一步了",
            "到哪了",
            "处理到哪一步了",
            "处理怎么样了",
            "状态",
            "卡在",
            "检测中",
            "一直没动",
            "一直没结果",
            "还没结果",
        )
    )
    if has_progress_cue:
        return "sop", "after_sales_progress", "after_sales"

    if any(
        keyword in message
        for keyword in ("需要准备什么材料", "要准备什么材料", "需要准备什么", "要准备什么", "材料", "凭证")
    ):
        return "policy", "policy_qa", "after_sales"

    if any(keyword in message for keyword in ("运费谁承担", "谁承担运费", "寄回", "打包", "入口", "流程", "多久处理", "时效")):
        return "sop", "sop_qa", "after_sales"

    if "怎么申请" in message:
        return "sop", "sop_qa", "after_sales"

    if any(keyword in message for keyword in ("几天内", "还能", "可以吗", "能不能", "是否", "条件", "规则")):
        return "policy", "policy_qa", "after_sales"

    has_apply_cue = any(keyword in message for keyword in ("我要", "帮我", "发起", "安排", "处理"))
    if resolved_facts.get("after_sales_type") and (
        resolved_facts.get("order_id") or "订单" in message
    ):
        return "sop", "after_sales_apply", "after_sales"
    if has_apply_cue or ("申请" in message and "怎么申请" not in message):
        return "sop", "after_sales_apply", "after_sales"

    if any(keyword in message for keyword in ("保修", "条件", "还能", "可以吗", "能不能", "是否")):
        return "policy", "policy_qa", "after_sales"

    return "unknown", "unknown_qa", "after_sales"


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
        "然后呢",
        "下一步呢",
        "接下来呢",
        "那现在怎么办",
        "继续",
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


def _looks_like_explicit_complaint(message: str) -> bool:
    complaint_keywords = ("投诉", "赔偿", "升级处理", "我要举报", "我要投诉")
    return any(keyword in message for keyword in complaint_keywords)


def _looks_like_after_sales_dispute(message: str) -> bool:
    dispute_keywords = ("不认可", "拒保", "争议", "复核", "复检")
    after_sales_dispute_context = ("质量问题", "检测结果", "检测", "保修", "售后", "维修")
    return any(keyword in message for keyword in dispute_keywords) and any(
        keyword in message for keyword in after_sales_dispute_context
    )


def _build_route_reason(
    message: str,
    *,
    intent: IntentType,
    scenario: str,
    category_hint: str | None,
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
        return f"识别为售后申请请求，路由到 {scenario} 场景；依据：命中售后申请或售后类型表达。"

    if scenario == "after_sales_progress":
        return f"识别为售后进度查询，路由到 {scenario} 场景；依据：命中售后单号、进度或处理节点类表达。"

    if scenario == "sop_qa" and category_hint == "after_sales":
        return f"识别为售后流程咨询，路由到 {scenario} 场景；依据：命中入口、寄回、打包或流程类表达。"

    if scenario == "policy_qa" and category_hint == "after_sales":
        return f"识别为售后规则咨询，路由到 {scenario} 场景；依据：命中保修、退换条件、材料或运费类表达。"

    if intent == "campaign":
        return f"识别为活动优惠咨询，路由到 {scenario} 场景；依据：命中优惠券、折扣、积分等关键词。"

    if intent == "policy":
        return f"识别为规则政策咨询，路由到 {scenario} 场景；依据：命中退款、保修、发票或运费关键词。"

    if intent == "product":
        return f"识别为商品咨询，路由到 {scenario} 场景；依据：命中商品参数、材质或兼容性关键词。"

    if intent == "sop":
        return f"识别为流程咨询，路由到 {scenario} 场景；依据：命中售后、客服或人工处理表达。"

    return f"根据当前消息路由到 {scenario} 场景。"


def _build_skill_hints(*, scenario: str, category_hint: str | None) -> dict[str, object]:
    if category_hint == "after_sales" or scenario in {
        "after_sales_apply",
        "after_sales_progress",
        "complaint_escalation",
    }:
        return {
            "candidate_skills": ["after_sales"],
            "domain": "after_sales",
        }
    return {
        "candidate_skills": [],
    }


def _resolve_category_hint_for_scenario(scenario: str, *, fallback: str | None) -> str | None:
    if scenario in {"after_sales_apply", "after_sales_progress", "complaint_escalation"}:
        return "after_sales"
    if scenario in {"sop_qa", "policy_qa"} and fallback == "after_sales":
        return "after_sales"
    return fallback
