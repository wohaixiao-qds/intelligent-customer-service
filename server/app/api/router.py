from fastapi import APIRouter

from app.api.routes import (
    audit_logs,
    auth,
    chat,
    evals,
    feedback,
    health,
    knowledge,
    prompts,
    retrieval,
    tickets,
    traces,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, tags=["auth"])
api_router.include_router(audit_logs.router, tags=["audit"])
api_router.include_router(chat.router, prefix="/chat", tags=["chat"])
api_router.include_router(evals.router, prefix="/evals", tags=["evals"])
api_router.include_router(feedback.router, prefix="/feedback", tags=["feedback"])
api_router.include_router(knowledge.router, prefix="/knowledge", tags=["knowledge"])
api_router.include_router(prompts.router, prefix="/prompts", tags=["prompts"])
api_router.include_router(retrieval.router, prefix="/retrieval", tags=["retrieval"])
api_router.include_router(tickets.router, tags=["tickets"])
api_router.include_router(traces.router, prefix="/traces", tags=["traces"])
