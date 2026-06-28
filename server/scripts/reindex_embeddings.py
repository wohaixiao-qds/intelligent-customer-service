from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
SERVER_DIR = ROOT_DIR / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.knowledge import KnowledgeChunk
from app.services.embedding import embed_texts


def main() -> None:
    parser = argparse.ArgumentParser(description="Rebuild chunk embeddings with current model.")
    parser.add_argument(
        "--batch-size",
        type=int,
        default=64,
        help="编码批大小（默认 64）。",
    )
    parser.add_argument(
        "--only-null",
        action="store_true",
        help="只重建 embedding 为空的 chunk。",
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        stmt = select(KnowledgeChunk)
        if args.only_null:
            stmt = stmt.where(KnowledgeChunk.embedding.is_(None))
        chunks = list(db.scalars(stmt.order_by(KnowledgeChunk.created_at)))
        total = len(chunks)
        if total == 0:
            print("没有需要重建的 chunk。")
            return

        print(f"开始重建 {total} 条 chunk 向量，batch_size={args.batch_size} ...")
        success = 0
        failed = 0
        for start in range(0, total, args.batch_size):
            batch = chunks[start : start + args.batch_size]
            try:
                vectors = embed_texts([chunk.content for chunk in batch])
            except Exception as exc:  # noqa: BLE001
                print(f"  批 {start // args.batch_size} 编码失败: {exc}")
                failed += len(batch)
                continue

            for chunk, vector in zip(batch, vectors, strict=True):
                chunk.embedding = vector
            db.commit()
            success += len(batch)
            print(f"  已处理 {min(start + args.batch_size, total)}/{total}")

        print(f"完成：成功 {success}，失败 {failed}。")


if __name__ == "__main__":
    main()
