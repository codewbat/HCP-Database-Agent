from sqlalchemy import Column, Integer, String, DateTime, Text, Float, JSON, Enum
from datetime import datetime
import enum
from app.database import Base

class InteractionType(enum.Enum):
    MEETING = "meeting"
    PHONE_CALL = "phone_call"
    EMAIL = "email"
    OTHER = "other"

class Interaction(Base):
    __tablename__ = "interactions"
    
    id = Column(Integer, primary_key=True, index=True)
    hcp_id = Column(String(50), nullable=False)
    hcp_name = Column(String(200))
    hcp_email = Column(String(200), nullable=True)
    hcp_phone = Column(String(20), nullable=True)
    hcp_specialty = Column(String(100), nullable=True)
    interaction_type = Column(Enum(InteractionType))
    interaction_date = Column(DateTime, default=datetime.utcnow)
    duration_minutes = Column(Integer, nullable=True)
    
    # Core fields
    summary = Column(Text, nullable=True)
    notes = Column(Text, nullable=False)
    sentiment_score = Column(Float, default=0.5)  # -1 to 1 or 0 to 1
    
    # AI-extracted fields
    key_insights = Column(JSON, default=list)      # List of key points
    action_items = Column(JSON, default=list)      # List of follow-up tasks
    product_discussed = Column(JSON, default=list)  # List of products
    
    # Location
    location = Column(String(200), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
