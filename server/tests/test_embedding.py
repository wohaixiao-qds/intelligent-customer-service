from app.services.embedding import embed_text


def test_embed_text_is_deterministic() -> None:
    first = embed_text("退换货规则")
    second = embed_text("退换货规则")

    assert first == second
    assert len(first) == 1536


def test_embed_text_is_normalized() -> None:
    vector = embed_text("优惠券和退款规则")
    norm = sum(value * value for value in vector)

    assert 0.99 <= norm <= 1.01
