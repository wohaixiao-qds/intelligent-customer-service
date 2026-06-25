from app.services.chunking import build_chunks


def test_build_chunks_splits_paragraphs() -> None:
    content = "第一段介绍商品信息。\n\n第二段介绍退换货规则。"

    chunks = build_chunks(content)

    assert len(chunks) == 2
    assert chunks[0].chunk_index == 0
    assert "商品信息" in chunks[0].content
    assert "退换货规则" in chunks[1].content


def test_build_chunks_extracts_keywords() -> None:
    chunks = build_chunks("优惠券使用后，退款按实际支付金额返还。")

    assert chunks
    assert any("优惠券" in keyword or "退款" in keyword for keyword in chunks[0].keywords)
