"""Module 8: AI Farming Assistant API."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.security import get_current_farmer
from app.db.database import get_db
from app.db.models import AssistantMessage, Farmer
from app.schemas.services import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantMessageOut,
    AssistantStatus,
)
from app.services.assistant_service import generate_assistant_reply, get_assistant_status

router = APIRouter(prefix="/api/assistant", tags=["AI Farming Assistant"])


@router.get("/status", response_model=AssistantStatus)
def assistant_status() -> AssistantStatus:
    """Report whether a real LLM API key is configured in environment variables."""
    return AssistantStatus(**get_assistant_status())


@router.get("/history", response_model=list[AssistantMessageOut])
def assistant_history(
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
) -> list[AssistantMessageOut]:
    """Return the logged-in farmer's recent AI assistant messages."""
    rows = (
        db.query(AssistantMessage)
        .filter(AssistantMessage.farmer_id == current_farmer.id)
        .order_by(AssistantMessage.created_at.asc())
        .limit(50)
        .all()
    )
    return [AssistantMessageOut.model_validate(r) for r in rows]


@router.post("/chat", response_model=AssistantChatResponse, status_code=status.HTTP_201_CREATED)
async def assistant_chat(
    payload: AssistantChatRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
) -> AssistantChatResponse:
    """Forward a farming question to the configured LLM API and store both turns."""
    user_text = payload.message.strip()
    prior_rows = (
        db.query(AssistantMessage)
        .filter(AssistantMessage.farmer_id == current_farmer.id)
        .order_by(AssistantMessage.created_at.desc())
        .limit(10)
        .all()
    )
    history = [{"role": r.role, "content": r.content} for r in reversed(prior_rows)]

    # Call the real LLM first so we never pollute chat history when unconfigured/failing.
    reply_text, provider_label = await generate_assistant_reply(
        farmer=current_farmer,
        history=history,
        user_message=user_text,
        db=db,
    )

    user_msg = AssistantMessage(farmer_id=current_farmer.id, role="user", content=user_text)
    assistant_msg = AssistantMessage(
        farmer_id=current_farmer.id,
        role="assistant",
        content=reply_text,
        provider=provider_label,
    )
    db.add_all([user_msg, assistant_msg])
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return AssistantChatResponse(
        user_message=AssistantMessageOut.model_validate(user_msg),
        assistant_message=AssistantMessageOut.model_validate(assistant_msg),
    )


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
def clear_assistant_history(
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
) -> None:
    """Delete all saved assistant messages for the authenticated farmer."""
    db.query(AssistantMessage).filter(AssistantMessage.farmer_id == current_farmer.id).delete()
    db.commit()
