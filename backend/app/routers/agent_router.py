from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agent import run_agent_turn, stream_agent_turn
from app.auth import create_access_token, get_current_user
from app.db import get_db
from app.models import User
from app.order_simulator import simulate_order_lifecycle

router = APIRouter(prefix="/api/agent", tags=["agent"])


class ChatIn(BaseModel):
    message: str
    session_id: Optional[str] = None


@router.post("/chat")
async def api_chat(
    payload: ChatIn,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        token = create_access_token(current_user.id)
        res = run_agent_turn(
            db, current_user, payload.message, session_id=payload.session_id, user_token=token
        )
        if res.get("placed_order_id"):
            background_tasks.add_task(simulate_order_lifecycle, res["placed_order_id"])
        return res
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e


@router.post("/chat/stream")
async def api_chat_stream(
    payload: ChatIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = create_access_token(current_user.id)
    return StreamingResponse(
        stream_agent_turn(
            db, current_user, payload.message, session_id=payload.session_id, user_token=token
        ),
        media_type="text/event-stream",
    )
