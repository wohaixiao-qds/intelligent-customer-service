from __future__ import annotations

from app.prompts import render_prompt
from app.schemas.chat import CitationItem
from app.schemas.retrieval import RetrievalHit
from app.services.agents.handoff import build_handoff_payload
from app.services.agents.model_router import select_model_route
from app.services.agents.state import AgentState
from app.services.confidence import classify_confidence


def build_response(state: AgentState) -> AgentState:
    model_route = select_model_route(state)
    query = state.get("normalized_query") or state["request"].message
    next_action = state.get("next_action")
    response_mode = state.get("response_mode")
    if response_mode == "direct_response":
        return _build_direct_response(state)

    hits = state.get("retrieval_hits", [])
    if not hits:
        answer = _render_state_prompt(state, "response_insufficient_knowledge")
        action = "clarify" if next_action != "handoff" else "handoff"
        payload = None
        reason = None
        if action == "handoff":
            payload = build_handoff_payload(
                {
                    **state,
                    "answer": answer,
                    "draft_answer": answer,
                    "action": action,
                }
            )
            reason = payload.handoff_reason
        return {
            "answer": answer,
            "draft_answer": answer,
            "confidence": 0.2,
            "confidence_level": "low",
            "action": action,
            "citations": [],
            "decision_reason": "当前没有检索到可用知识，转入澄清。",
            "handoff_reason": reason,
            "handoff_payload": payload,
            "model_route": model_route,
        }

    top_hit = hits[0]
    supporting_hits = _select_supporting_hits(hits)
    citations = [
        CitationItem(
            document_id=hit.document_id,
            chunk_id=hit.chunk_id,
            title=hit.title,
            category=hit.category,
            match_reason=hit.match_reason,
        )
        for hit in [top_hit, *supporting_hits]
    ]

    answer = _compose_answer(state, query, top_hit, supporting_hits)
    confidence = min(0.95, max(0.35, top_hit.score))
    return {
        "answer": answer,
        "draft_answer": answer,
        "confidence": confidence,
        "confidence_level": classify_confidence(confidence),
        "action": "reply",
        "citations": citations,
        "decision_reason": f"命中知识《{top_hit.title}》，生成回复。",
        "model_route": model_route,
    }


def _build_direct_response(state: AgentState) -> AgentState:
    model_route = select_model_route(state)
    next_action = state.get("next_action", "clarify")
    scenario = state.get("scenario", "unknown_qa")
    missing_slots = list(state.get("missing_slots") or [])
    tool_results = list(state.get("tool_results") or [])

    if next_action == "handoff":
        answer = _render_state_prompt(state, "direct_handoff")
        payload = build_handoff_payload(
            {
                **state,
                "answer": answer,
                "draft_answer": answer,
                "action": "handoff",
            }
        )
        return {
            "answer": answer,
            "draft_answer": answer,
            "confidence": 0.45,
            "confidence_level": classify_confidence(0.45),
            "action": "handoff",
            "citations": [],
            "handoff_reason": payload.handoff_reason,
            "handoff_payload": payload,
            "model_route": model_route,
        }

    if next_action == "clarify":
        answer = _build_clarify_message(state, scenario, missing_slots)
        return {
            "answer": answer,
            "draft_answer": answer,
            "confidence": 0.3,
            "confidence_level": classify_confidence(0.3),
            "action": "clarify",
            "citations": [],
            "model_route": model_route,
        }

    if tool_results:
        answer = _build_tool_answer(state, scenario, tool_results[0])
        return {
            "answer": answer,
            "draft_answer": answer,
            "confidence": 0.88,
            "confidence_level": classify_confidence(0.88),
            "action": "reply",
            "citations": [],
            "model_route": model_route,
        }

    answer = "我已经理解你的问题，但目前还缺少可用证据，建议补充更多信息。"
    return {
        "answer": answer,
        "draft_answer": answer,
        "confidence": 0.25,
        "confidence_level": classify_confidence(0.25),
        "action": "clarify",
        "citations": [],
        "model_route": model_route,
    }


def _compose_answer(
    state: AgentState,
    query: str,
    top_hit: RetrievalHit,
    supporting_hits: list[RetrievalHit],
) -> str:
    if _should_use_same_document_support(query, top_hit, supporting_hits):
        support = supporting_hits[0]
        return _render_state_prompt(
            state,
            "knowledge_answer_with_support",
            top_title=top_hit.title,
            support_title=support.title,
            top_content=top_hit.content,
            support_content=support.content,
        )

    if supporting_hits and any(keyword in query for keyword in ("优惠券", "活动", "退款", "退货")):
        support = supporting_hits[0]
        return _render_state_prompt(
            state,
            "knowledge_answer_with_support",
            top_title=top_hit.title,
            support_title=support.title,
            top_content=top_hit.content,
            support_content=support.content,
        )

    return _render_state_prompt(
        state,
        "knowledge_answer",
        top_title=top_hit.title,
        top_content=top_hit.content,
    )


def _select_supporting_hits(hits: list[RetrievalHit]) -> list[RetrievalHit]:
    if len(hits) < 2:
        return []

    top_hit = hits[0]
    for candidate in hits[1:]:
        if (
            candidate.document_id == top_hit.document_id
            and candidate.title == top_hit.title
            and candidate.score >= 0.15
        ):
            return [candidate]
        if candidate.document_id == top_hit.document_id:
            continue
        if candidate.title == top_hit.title:
            continue
        if candidate.score < 0.6:
            continue
        if candidate.score < top_hit.score * 0.65:
            continue
        return [candidate]

    return []


def _should_use_same_document_support(
    query: str,
    top_hit: RetrievalHit,
    supporting_hits: list[RetrievalHit],
) -> bool:
    if not supporting_hits:
        return False
    support = supporting_hits[0]
    if support.document_id != top_hit.document_id:
        return False

    after_sales_keywords = ("进水", "受潮", "保修", "维修", "能修吗", "坏了", "故障")
    return any(keyword in query for keyword in after_sales_keywords)


def _build_clarify_message(state: AgentState, scenario: str, missing_slots: list[str]) -> str:
    clarify_reason_code = str(state.get("clarify_reason_code") or "").strip()
    route_signals = dict(state.get("route_signals") or {})
    topic_signals = dict(state.get("topic_signals") or {})
    detected_topics = [
        str(item)
        for item in (
            list(route_signals.get("detected_topics") or [])
            or list(topic_signals.get("query_topics") or [])
        )
    ]

    if (
        clarify_reason_code == "unsupported_capability"
        and route_signals.get("unsupported_capability") == "account_order_list_lookup"
    ):
        return (
            "当前我可以帮你查询单个订单的物流或签收进度，但还不能直接按账号汇总全部未签收订单。"
            "请提供订单号、物流单号，或下单手机号后四位，我先帮你查具体订单。"
        )

    if clarify_reason_code == "answerability_guard":
        if "发票" in str(state.get("normalized_query") or state["request"].message):
            return (
                "我先确认一下，你是想咨询开票/补开发票规则，还是要发起具体开票处理？"
                "如果需要处理，请补充订单号。"
            )
        if "campaign" in detected_topics:
            return "我先确认一下，你是想咨询优惠券/活动规则，还是想处理某笔订单、退款或售后问题？"
        return (
            "我先确认一下，你是想咨询规则说明，还是希望我帮你处理一笔具体订单/售后/退款问题？"
            "请补充更具体的诉求。"
        )

    if clarify_reason_code in {
        "route_ambiguous",
        "route_inconsistent",
        "off_topic_answer",
        "weak_answer_alignment",
    }:
        if route_signals.get("multi_intent"):
            return (
                "我识别到你这条消息里包含多个并列诉求。"
                "为了避免答非所问，请先告诉我你想优先处理哪一个：规则咨询、订单查询、退款进度，还是售后申请？"
            )
        if "order" in detected_topics and "refund" in detected_topics:
            return (
                "我先确认一下，你是想查询订单物流/签收状态，还是想查询退款进度？"
                "请补充订单号或退款单号。"
            )
        if "order" in detected_topics:
            if scenario == "account_order_list_lookup":
                return (
                    "为了帮你查询当前账号下的未签收订单，请先确认登录账号，"
                    "或提供下单手机号后四位。"
                )
            return _render_state_prompt(state, "clarify_order_tracking")
        if "refund" in detected_topics:
            return _render_state_prompt(state, "clarify_refund_progress")
        if "after_sales" in detected_topics:
            return _render_state_prompt(state, "clarify_after_sales_apply")
        if "campaign" in detected_topics:
            return "我先确认一下，你是想咨询优惠券/活动规则，还是想查询订单或退款状态？"

    if scenario == "account_order_list_lookup":
        return "为了帮你查询当前账号下的未签收订单，请先确认登录账号，或提供下单手机号后四位。"
    if scenario == "order_tracking":
        return _render_state_prompt(state, "clarify_order_tracking")
    if scenario == "refund_progress":
        return _render_state_prompt(state, "clarify_refund_progress")
    if scenario == "after_sales_apply":
        return _render_state_prompt(state, "clarify_after_sales_apply")
    if missing_slots:
        return _render_state_prompt(
            state,
            "clarify_generic",
            missing_slots="、".join(missing_slots),
        )
    return "为了继续处理你的问题，请补充更具体的信息。"


def _build_tool_answer(
    state: AgentState,
    scenario: str,
    tool_result: dict[str, object],
) -> str:
    data = dict(tool_result.get("data") or {})
    if scenario == "account_order_list_lookup":
        orders = list(data.get("orders") or [])
        if not orders:
            return "我刚帮你查过了，当前账号下暂时没有未签收订单。"

        order_lines = "\n".join(
            f"{index + 1}. 订单 {item.get('order_id', '--')} · "
            f"{item.get('product_name', '商品待确认')} · "
            f"{item.get('shipping_status', '状态待确认')} · "
            f"最新节点：{item.get('latest_node', '暂无更新')} · "
            f"预计送达：{item.get('estimated_delivery', '待确认')}"
            for index, item in enumerate(orders[:3])
        )
        return _render_state_prompt(
            state,
            "tool_account_order_list_answer",
            unsigned_count=data.get("unsigned_count", len(orders)),
            order_lines=order_lines,
        )
    if scenario == "order_tracking":
        return _render_state_prompt(
            state,
            "tool_order_tracking_answer",
            latest_node=data.get("latest_node", "暂无更新"),
            estimated_delivery=data.get("estimated_delivery", "待确认"),
        )
    if scenario == "refund_progress":
        return _render_state_prompt(
            state,
            "tool_refund_progress_answer",
            refund_status=data.get("refund_status", "处理中"),
            latest_node=data.get("latest_node", "暂无更新"),
        )
    return _render_state_prompt(state, "tool_generic_answer")


def _render_state_prompt(state: AgentState, name: str, **values: object) -> str:
    request = state["request"]
    selector = str(request.session_id) if request.session_id is not None else None
    return render_prompt(name, selector=selector, **values)
