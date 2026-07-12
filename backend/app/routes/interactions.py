from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
import os
import groq

from app.database import get_db
from app.models.interaction import Interaction, InteractionType
from app.schemas.interaction import InteractionCreate, InteractionResponse
from app.agents.hcp_agent import HCPAgent
from app.agents.tools import HCPTools

router = APIRouter(prefix="/api/interactions", tags=["interactions"])

def get_groq_client():
    api_key = os.getenv("GROQ_API_KEY", "")
    return groq.Groq(api_key=api_key)

@router.get("", response_model=List[InteractionResponse])
async def list_interactions(db: Session = Depends(get_db)):
    """Retrieve all logged interactions"""
    interactions = db.query(Interaction).order_by(Interaction.created_at.desc()).all()
    return interactions

@router.post("/log")
async def log_interaction(
    interaction: InteractionCreate,
    db: Session = Depends(get_db)
):
    """Log a new HCP interaction using the HCPTools / Agent analysis"""
    groq_client = get_groq_client()
    tools = HCPTools(db, groq_client)
    
    # Use log_interaction tool
    result = await tools.log_interaction(interaction.dict())
    if result.get("status") == "error":
        raise HTTPException(status_code=500, detail=result.get("message"))
    
    return result.get("interaction")

@router.post("/chat")
async def chat_interaction(
    payload: Dict[str, Any],
    db: Session = Depends(get_db)
):
    """Process unstructured natural language interaction notes using LangGraph agent"""
    message = payload.get("message", "")
    if not message:
        raise HTTPException(status_code=400, detail="Message content is required")
        
    agent = HCPAgent(db)
    result = await agent.run(message)
    
    if result.get("errors"):
        raise HTTPException(status_code=500, detail=", ".join(result["errors"]))
    return {
        "reply": result.get("reply"),
        "interaction": result.get("interaction")
    }

@router.put("/{interaction_id}")
async def edit_interaction(
    interaction_id: int,
    updates: Dict[str, Any],
    db: Session = Depends(get_db)
):
    """Edit an existing interaction and re-run AI analysis if notes change"""
    groq_client = get_groq_client()
    tools = HCPTools(db, groq_client)
    result = await tools.edit_interaction(interaction_id, updates)
    if result.get("status") == "error":
        raise HTTPException(status_code=404, detail=result.get("message"))
    return result.get("interaction")

@router.get("/{interaction_id}/analyze")
async def analyze_interaction(
    interaction_id: int,
    db: Session = Depends(get_db)
):
    """Perform a deep sentiment and engagement analysis on the interaction"""
    groq_client = get_groq_client()
    tools = HCPTools(db, groq_client)
    result = await tools.analyze_sentiment(interaction_id)
    if result.get("status") == "error":
        raise HTTPException(status_code=404, detail=result.get("message"))
    return result.get("sentiment_details")

@router.post("/{interaction_id}/schedule-followup")
async def schedule_followup(
    interaction_id: int,
    suggested_date: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Schedule follow-up timing and details based on interaction notes"""
    groq_client = get_groq_client()
    tools = HCPTools(db, groq_client)
    result = await tools.schedule_follow_up(interaction_id, suggested_date)
    if result.get("status") == "error":
        raise HTTPException(status_code=404, detail=result.get("message"))
    return result.get("follow_up")

@router.get("/hcp/{hcp_id}/profile")
async def get_hcp_profile(
    hcp_id: str,
    db: Session = Depends(get_db)
):
    """Get a consolidated profile analysis of the HCP based on interaction history"""
    groq_client = get_groq_client()
    tools = HCPTools(db, groq_client)
    result = await tools.get_hcp_profile(hcp_id)
    if isinstance(result, dict) and result.get("status") == "error":
        raise HTTPException(status_code=500, detail=result.get("message"))
    return result
