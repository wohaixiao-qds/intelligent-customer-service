from contextlib import asynccontextmanager
from threading import Thread

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.services.embedding import warmup_embedding_model


def _start_embedding_warmup() -> None:
    worker = Thread(target=warmup_embedding_model, name="embedding-warmup", daemon=True)
    worker.start()


@asynccontextmanager
async def lifespan(_: FastAPI):
    _start_embedding_warmup()
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_prefix)
