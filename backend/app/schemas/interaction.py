from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
from enum import Enum

class InteractionType(str, Enum):
    MEETING = "meeting"
    PHONE_CALL = "phone_call"
    EMAIL = "email"
    OTHER = "other"

class InteractionCreate(BaseModel):
    # HCP Information
    hcp_id: str
    hcp_name: str
    hcp_email: Optional[str] = None
    hcp_phone: Optional[str] = None
    hcp_specialty: Optional[str] = None
    
    # Interaction Details
    interaction_type: InteractionType
    date: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    
    # Content
    notes: str
    location: Optional[str] = None
    
    # AI will generate these optionally/alternatively if not provided
    summary: Optional[str] = None
    sentiment_score: Optional[float] = None
    key_insights: Optional[List[str]] = None
    action_items: Optional[List[str]] = None
    product_discussed: Optional[List[str]] = None

class InteractionResponse(BaseModel):
    id: int
    hcp_id: str
    hcp_name: str
    hcp_email: Optional[str] = None
    hcp_phone: Optional[str] = None
    hcp_specialty: Optional[str] = None
    interaction_type: InteractionType
    interaction_date: datetime
    duration_minutes: Optional[int] = None
    notes: str
    location: Optional[str] = None
    summary: Optional[str] = None
    sentiment_score: Optional[float] = None
    key_insights: Optional[List[str]] = None
    action_items: Optional[List[str]] = None
    product_discussed: Optional[List[str]] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
