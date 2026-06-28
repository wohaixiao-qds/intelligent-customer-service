from __future__ import annotations

import json
from pathlib import Path

from app.db.session import SessionLocal
from app.schemas.knowledge import KnowledgeCreate, KnowledgePublishRequest, KnowledgeUpdate
from app.services.auth_service import ensure_default_enterprise
from app.services.knowledge_service import (
    create_document,
    get_document_detail,
    list_documents,
    publish_document,
    update_document,
)

DATA_FILE = Path(__file__).resolve().parent / "data" / "demo_knowledge.json"
AFTER_SALES_DOCS_DIR = (
    Path(__file__).resolve().parents[2] / "docs" / "after-sales" / "knowledge"
)
CAMPAIGN_DOCS_DIR = Path(__file__).resolve().parents[2] / "docs" / "campaign" / "knowledge"
REFUND_DOCS_DIR = Path(__file__).resolve().parents[2] / "docs" / "refund" / "knowledge"
ORDER_DOCS_DIR = Path(__file__).resolve().parents[2] / "docs" / "order" / "knowledge"
LOGISTICS_DOCS_DIR = Path(__file__).resolve().parents[2] / "docs" / "logistics" / "knowledge"

AFTER_SALES_KNOWLEDGE_SPECS: list[dict[str, object]] = [
    {
        "filename": "K001-after-sales-entry-and-scope.md",
        "title": "售后申请入口与适用范围说明",
        "category": "sop",
        "tags": ["after-sales", "entry", "workflow", "scope"],
        "source": "售后场景文档",
        "source_ref": "AFTER-SALES-K001",
        "priority": 92,
        "owner": "service-ops",
        "extra_metadata": {
            "domain": "after_sales",
            "subdomain": "application_entry",
            "journey_stage": "after_sales",
            "scenario": ["sop_qa"],
            "knowledge_type": "sop",
            "risk_level": "medium",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["all"],
            "audience": "agent",
            "entities": ["topic:application_entry", "topic:eligibility_scope"],
        },
    },
    {
        "filename": "K002-return-and-exchange-rules.md",
        "title": "退货换货条件与限制规则",
        "category": "policy",
        "tags": ["after-sales", "return", "exchange", "eligibility"],
        "source": "售后场景文档",
        "source_ref": "AFTER-SALES-K002",
        "priority": 91,
        "owner": "customer-success",
        "extra_metadata": {
            "domain": "after_sales",
            "subdomain": "return_exchange_rule",
            "journey_stage": "after_sales",
            "scenario": ["policy_qa"],
            "knowledge_type": "policy",
            "risk_level": "medium",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["all"],
            "audience": "agent",
            "entities": ["after_sales_type:return", "after_sales_type:exchange"],
        },
    },
    {
        "filename": "K003-warranty-and-repair-rules.md",
        "title": "保修范围、维修条件与非保情形说明",
        "category": "policy",
        "tags": ["after-sales", "warranty", "repair", "non-warranty"],
        "source": "售后场景文档",
        "source_ref": "AFTER-SALES-K003",
        "priority": 93,
        "owner": "customer-success",
        "extra_metadata": {
            "domain": "after_sales",
            "subdomain": "warranty_rule",
            "journey_stage": "after_sales",
            "scenario": ["policy_qa"],
            "knowledge_type": "policy",
            "risk_level": "medium",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["all"],
            "audience": "agent",
            "entities": ["topic:warranty", "topic:repair", "issue:water_damage"],
        },
    },
    {
        "filename": "K004-after-sales-material-requirements.md",
        "title": "售后申请所需材料与凭证要求",
        "category": "policy",
        "tags": ["after-sales", "materials", "evidence", "requirements"],
        "source": "售后场景文档",
        "source_ref": "AFTER-SALES-K004",
        "priority": 90,
        "owner": "customer-success",
        "extra_metadata": {
            "domain": "after_sales",
            "subdomain": "material_requirement",
            "journey_stage": "after_sales",
            "scenario": ["policy_qa", "sop_qa"],
            "knowledge_type": "policy",
            "risk_level": "medium",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["all"],
            "audience": "agent",
            "entities": ["topic:materials", "topic:evidence"],
        },
    },
    {
        "filename": "K005-reverse-logistics-and-timeline.md",
        "title": "退回寄送、打包规范与处理时效说明",
        "category": "sop",
        "tags": ["after-sales", "reverse-logistics", "timeline", "packing"],
        "source": "售后场景文档",
        "source_ref": "AFTER-SALES-K005",
        "priority": 92,
        "owner": "service-ops",
        "extra_metadata": {
            "domain": "after_sales",
            "subdomain": "reverse_logistics",
            "journey_stage": "after_sales",
            "scenario": ["sop_qa", "after_sales_progress"],
            "knowledge_type": "sop",
            "risk_level": "medium",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["all"],
            "audience": "agent",
            "entities": ["topic:shipping_back", "topic:timeline", "topic:fee_rule"],
        },
    },
    {
        "filename": "K006-after-sales-progress-dispute-and-escalation.md",
        "title": "售后进度异常、拒保争议与升级处理说明",
        "category": "sop",
        "tags": ["after-sales", "progress", "dispute", "escalation"],
        "source": "售后场景文档",
        "source_ref": "AFTER-SALES-K006",
        "priority": 94,
        "owner": "customer-success",
        "extra_metadata": {
            "domain": "after_sales",
            "subdomain": "after_sales_progress_dispute",
            "journey_stage": "after_sales",
            "scenario": ["after_sales_progress", "complaint_escalation", "sop_qa"],
            "knowledge_type": "risk_rule",
            "risk_level": "high",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["all"],
            "audience": "agent",
            "entities": [
                "topic:progress_exception",
                "topic:quality_dispute",
                "topic:escalation",
            ],
        },
    },
]

CAMPAIGN_KNOWLEDGE_SPECS: list[dict[str, object]] = [
    {
        "filename": "C001-coupon-stacking-and-refund-rules.md",
        "title": "优惠券、满减叠加与退款分摊规则",
        "category": "campaign",
        "tags": ["campaign", "coupon", "stacking", "refund"],
        "source": "活动场景文档",
        "source_ref": "CAMPAIGN-C001",
        "priority": 95,
        "owner": "marketing-ops",
        "extra_metadata": {
            "domain": "campaign",
            "subdomain": "coupon_refund_allocation",
            "journey_stage": "refund",
            "scenario": ["campaign_qa", "policy_qa"],
            "knowledge_type": "policy",
            "risk_level": "medium",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["normal", "presale"],
            "audience": "agent",
            "entities": [
                "campaign_type:coupon",
                "campaign_type:full_reduction",
                "topic:stacking",
                "topic:refund_split",
            ],
        },
    },
    {
        "filename": "C002-presale-and-gift-rules.md",
        "title": "预售定金、尾款与赠品发放规则",
        "category": "campaign",
        "tags": ["campaign", "presale", "deposit", "gift"],
        "source": "活动场景文档",
        "source_ref": "CAMPAIGN-C002",
        "priority": 91,
        "owner": "marketing-ops",
        "extra_metadata": {
            "domain": "campaign",
            "subdomain": "presale_gift_rule",
            "journey_stage": "payment",
            "scenario": ["campaign_qa", "policy_qa"],
            "knowledge_type": "policy",
            "risk_level": "medium",
            "product_line": "all",
            "applicable_channel": ["web", "app", "livestream"],
            "applicable_order_type": ["presale"],
            "audience": "agent",
            "entities": [
                "campaign_type:presale",
                "campaign_type:gift",
                "topic:deposit",
                "topic:tail_payment",
            ],
        },
    },
]

REFUND_KNOWLEDGE_SPECS: list[dict[str, object]] = [
    {
        "filename": "R001-refund-entry-and-condition-rules.md",
        "title": "退款申请入口、条件与常见限制",
        "category": "policy",
        "tags": ["refund", "entry", "eligibility", "order-status"],
        "source": "退款场景文档",
        "source_ref": "REFUND-R001",
        "priority": 94,
        "owner": "customer-success",
        "extra_metadata": {
            "domain": "refund",
            "subdomain": "refund_entry_rule",
            "journey_stage": "refund",
            "scenario": ["policy_qa", "refund_progress"],
            "knowledge_type": "policy",
            "risk_level": "medium",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["all"],
            "audience": "agent",
            "entities": [
                "topic:refund_entry",
                "topic:eligibility_scope",
                "topic:order_status",
            ],
        },
    },
    {
        "filename": "R002-refund-timeline-and-destination.md",
        "title": "退款到账时效与退回路径说明",
        "category": "policy",
        "tags": ["refund", "timeline", "destination", "payment-route"],
        "source": "退款场景文档",
        "source_ref": "REFUND-R002",
        "priority": 96,
        "owner": "customer-success",
        "extra_metadata": {
            "domain": "refund",
            "subdomain": "refund_timeline_destination",
            "journey_stage": "refund",
            "scenario": ["refund_progress", "policy_qa"],
            "knowledge_type": "faq",
            "risk_level": "medium",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["all"],
            "audience": "agent",
            "entities": [
                "topic:refund_timeline",
                "topic:refund_destination",
                "topic:payment_route",
            ],
        },
    },
]

ORDER_KNOWLEDGE_SPECS: list[dict[str, object]] = [
    {
        "filename": "O001-order-status-explanation.md",
        "title": "订单状态节点解释",
        "category": "policy",
        "tags": ["order", "status", "fulfillment", "tracking"],
        "source": "订单场景文档",
        "source_ref": "ORDER-O001",
        "priority": 93,
        "owner": "service-ops",
        "extra_metadata": {
            "domain": "order",
            "subdomain": "order_status_explanation",
            "journey_stage": "post_payment",
            "scenario": ["order_tracking", "policy_qa"],
            "knowledge_type": "faq",
            "risk_level": "low",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["all"],
            "audience": "agent",
            "entities": [
                "topic:order_status",
                "topic:fulfillment_stage",
                "topic:tracking_update",
            ],
        },
    },
    {
        "filename": "O002-order-change-and-cancel-rules.md",
        "title": "已下单订单修改、取消与地址变更规则",
        "category": "policy",
        "tags": ["order", "cancel", "address", "change"],
        "source": "订单场景文档",
        "source_ref": "ORDER-O002",
        "priority": 94,
        "owner": "service-ops",
        "extra_metadata": {
            "domain": "order",
            "subdomain": "order_change_cancel",
            "journey_stage": "post_payment",
            "scenario": ["policy_qa", "order_tracking"],
            "knowledge_type": "policy",
            "risk_level": "medium",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["all"],
            "audience": "agent",
            "entities": [
                "topic:order_cancel",
                "topic:address_change",
                "topic:delivery_intercept",
            ],
        },
    },
]

LOGISTICS_KNOWLEDGE_SPECS: list[dict[str, object]] = [
    {
        "filename": "L001-shipping-and-pickup-timeline.md",
        "title": "发货、揽收与物流更新时效说明",
        "category": "policy",
        "tags": ["logistics", "shipping", "pickup", "timeline"],
        "source": "物流场景文档",
        "source_ref": "LOGISTICS-L001",
        "priority": 92,
        "owner": "service-ops",
        "extra_metadata": {
            "domain": "logistics",
            "subdomain": "shipping_pickup_timeline",
            "journey_stage": "fulfillment",
            "scenario": ["order_tracking", "policy_qa"],
            "knowledge_type": "faq",
            "risk_level": "low",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["all"],
            "audience": "agent",
            "entities": [
                "topic:shipping_timeline",
                "topic:pickup_delay",
                "topic:tracking_sync",
            ],
        },
    },
    {
        "filename": "L002-delivery-exception-and-signoff-rules.md",
        "title": "异常签收、少件、破损处理规则",
        "category": "policy",
        "tags": ["logistics", "signoff", "damage", "missing-items"],
        "source": "物流场景文档",
        "source_ref": "LOGISTICS-L002",
        "priority": 95,
        "owner": "customer-success",
        "extra_metadata": {
            "domain": "logistics",
            "subdomain": "delivery_exception_signoff",
            "journey_stage": "delivery",
            "scenario": ["order_tracking", "policy_qa"],
            "knowledge_type": "policy",
            "risk_level": "medium",
            "product_line": "all",
            "applicable_channel": ["all"],
            "applicable_order_type": ["all"],
            "audience": "agent",
            "entities": [
                "topic:delivery_exception",
                "topic:signoff_dispute",
                "topic:damage_claim",
            ],
        },
    },
]


def _load_documents() -> list[KnowledgeCreate]:
    payload = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    documents = [
        KnowledgeCreate.model_validate(
            {
                **item,
                "extra_metadata": _infer_demo_metadata(item),
            }
        )
        for item in payload
    ]
    documents.extend(_load_curated_documents(AFTER_SALES_DOCS_DIR, AFTER_SALES_KNOWLEDGE_SPECS))
    documents.extend(_load_curated_documents(CAMPAIGN_DOCS_DIR, CAMPAIGN_KNOWLEDGE_SPECS))
    documents.extend(_load_curated_documents(REFUND_DOCS_DIR, REFUND_KNOWLEDGE_SPECS))
    documents.extend(_load_curated_documents(ORDER_DOCS_DIR, ORDER_KNOWLEDGE_SPECS))
    documents.extend(_load_curated_documents(LOGISTICS_DOCS_DIR, LOGISTICS_KNOWLEDGE_SPECS))
    return documents


def _load_curated_documents(
    docs_dir: Path, specs: list[dict[str, object]]
) -> list[KnowledgeCreate]:
    documents: list[KnowledgeCreate] = []

    for spec in specs:
        path = docs_dir / str(spec["filename"])
        raw_content = path.read_text(encoding="utf-8").strip()
        body_lines = raw_content.splitlines()
        if body_lines and body_lines[0].startswith("# "):
            raw_content = "\n".join(body_lines[1:]).strip()

        documents.append(
            KnowledgeCreate(
                title=str(spec["title"]),
                category=str(spec["category"]),
                tags=list(spec["tags"]),
                source=str(spec["source"]),
                source_ref=str(spec["source_ref"]),
                priority=int(spec["priority"]),
                owner=str(spec["owner"]),
                extra_metadata=dict(spec["extra_metadata"]),
                content=raw_content,
            )
        )

    return documents


def _infer_demo_metadata(payload: dict[str, object]) -> dict[str, object]:
    title = str(payload.get("title") or "")
    category = str(payload.get("category") or "")
    tags = [str(item) for item in list(payload.get("tags") or [])]

    domain = "account"
    subdomain = "general_faq"
    journey_stage = "post_payment"
    scenario = ["policy_qa"]
    knowledge_type = category
    risk_level = "low"

    if category == "product":
        domain = "product"
        subdomain = _first_tag(tags, fallback="product_information")
        journey_stage = "pre_purchase"
        scenario = ["product_qa"]
        knowledge_type = "product_spec"
    elif category == "campaign":
        domain = "campaign"
        subdomain = _first_tag(tags, fallback="campaign_rule")
        journey_stage = "refund" if any(tag == "refund" for tag in tags) else "pre_purchase"
        scenario = ["campaign_qa"]
        knowledge_type = "campaign"
        risk_level = "medium"
    elif category == "policy":
        if "发票" in title or "invoice" in tags:
            domain = "invoice"
            subdomain = "invoice_rule"
            journey_stage = "post_payment"
        elif "退款" in title or "refund" in tags:
            domain = "refund"
            subdomain = "refund_rule"
            journey_stage = "refund"
            scenario = ["policy_qa", "refund_progress"]
        elif "运费" in title or "保修" in title or "退货" in title or "换货" in title:
            domain = "after_sales"
            subdomain = _first_tag(tags, fallback="after_sales_rule")
            journey_stage = "after_sales"
        elif "签收" in title or "破损" in title:
            domain = "logistics"
            subdomain = "delivery_exception_rule"
            journey_stage = "delivery"
            scenario = ["policy_qa", "order_tracking"]
        else:
            domain = "order"
            subdomain = _first_tag(tags, fallback="order_policy")
            journey_stage = "post_payment"
        knowledge_type = "policy"
        risk_level = "medium"
    elif category == "sop":
        knowledge_type = "sop"
        risk_level = "medium"
        if "售后" in title:
            domain = "after_sales"
            subdomain = "after_sales_workflow"
            journey_stage = "after_sales"
            scenario = ["sop_qa", "after_sales_apply"]
        elif "物流" in title:
            domain = "logistics"
            subdomain = "logistics_exception_workflow"
            journey_stage = "delivery"
            scenario = ["order_tracking", "sop_qa"]
        elif "退款" in title:
            domain = "refund"
            subdomain = "refund_workflow"
            journey_stage = "refund"
            scenario = ["refund_progress", "sop_qa"]
        elif "投诉" in title or "赔偿" in title:
            domain = "complaint"
            subdomain = "complaint_escalation"
            journey_stage = "complaint"
            scenario = ["complaint_escalation"]
            knowledge_type = "risk_rule"
            risk_level = "high"

    product_line = "all"
    if "耳机" in title or "earbuds" in tags:
        product_line = "audio"
    elif "咖啡机" in title or "coffee" in tags:
        product_line = "small_appliance"
    elif "登机箱" in title or "luggage" in tags:
        product_line = "travel"
    elif "婴儿推车" in title or "stroller" in tags:
        product_line = "mother_baby"

    entities = [f"tag:{tag}" for tag in tags]
    return {
        "domain": domain,
        "subdomain": subdomain,
        "journey_stage": journey_stage,
        "scenario": scenario,
        "knowledge_type": knowledge_type,
        "risk_level": risk_level,
        "product_line": product_line,
        "applicable_channel": ["all"],
        "applicable_order_type": ["all"],
        "audience": "agent",
        "entities": entities,
    }


def _first_tag(tags: list[str], *, fallback: str) -> str:
    return tags[0].replace("-", "_") if tags else fallback


def main() -> None:
    demo_documents = _load_documents()

    with SessionLocal() as db:
        tenant, _, _ = ensure_default_enterprise(db)
        existing_documents = {item.title: item.id for item in list_documents(db, tenant.id)}

        created_count = 0
        updated_count = 0
        unchanged_count = 0

        for payload in demo_documents:
            document_id = existing_documents.get(payload.title)
            if document_id is None:
                created = create_document(db, tenant.id, payload)
                publish_document(db, tenant.id, created["id"], KnowledgePublishRequest())
                created_count += 1
                continue

            detail = get_document_detail(db, tenant.id, document_id)
            active_version = next(
                (
                    version
                    for version in detail.versions
                    if version.id == detail.current_version_id or version.is_active
                ),
                None,
            )

            content_changed = active_version is None or active_version.content != payload.content
            metadata_changed = any(
                (
                    detail.category != payload.category,
                    detail.tags != payload.tags,
                    detail.source != payload.source,
                    detail.source_ref != payload.source_ref,
                    detail.priority != payload.priority,
                    detail.effective_from != payload.effective_from,
                    detail.effective_to != payload.effective_to,
                    detail.owner != payload.owner,
                    detail.extra_metadata != payload.extra_metadata,
                )
            )

            if not content_changed and not metadata_changed and detail.status == "published":
                unchanged_count += 1
                continue

            update_document(
                db,
                tenant.id,
                document_id,
                KnowledgeUpdate(
                    category=payload.category,
                    tags=payload.tags,
                    source=payload.source,
                    source_ref=payload.source_ref,
                    priority=payload.priority,
                    effective_from=payload.effective_from,
                    effective_to=payload.effective_to,
                    owner=payload.owner,
                    extra_metadata=payload.extra_metadata,
                    content=payload.content if content_changed else None,
                    change_summary="Refresh enterprise demo dataset",
                ),
            )
            publish_document(db, tenant.id, document_id, KnowledgePublishRequest())
            updated_count += 1

    print(
        "Demo knowledge ready. "
        f"total={len(demo_documents)} created={created_count} "
        f"updated={updated_count} unchanged={unchanged_count}"
    )


if __name__ == "__main__":
    main()
