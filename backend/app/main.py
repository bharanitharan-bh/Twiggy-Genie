from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db import Base, engine
from app.routers import (
    agent_router,
    auth_router,
    cart_router,
    commerce_router,
    group_router,
    order_router,
)

app = FastAPI(title="Twiggy Genie API", version="1.0.0")

origins = [o.strip() for o in settings.BACKEND_CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(auth_router.eval_router)
app.include_router(commerce_router.router)
app.include_router(cart_router.router)
app.include_router(order_router.router)
app.include_router(group_router.router)
app.include_router(agent_router.router)


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)


@app.get("/health")
def health():
    return {"status": "ok"}
