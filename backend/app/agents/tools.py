import json
import re
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import groq

from app.models.interaction import Interaction, InteractionType
from app.agents.rag import query_vector_db

def parse_json_markdown(text: str) -> Dict[str, Any]:
    """Helper to parse JSON from LLM response which might be wrapped in markdown code blocks."""
    # Find block wrapped in ```json ... ``` or ``` ... ```
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if match:
        json_str = match.group(1).strip()
    else:
        json_str = text.strip()
    
    # Try to load
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        # Fallback regex for a very simple JSON structure or try cleaning it up
        # Replace common smart quotes, etc.
        json_str = json_str.replace("“", "\"").replace("”", "\"")
        try:
            return json.loads(json_str)
        except Exception:
            return {}

class HCPTools:
    def __init__(self, db: Session, groq_client: groq.Groq):
        self.db = db
        self.groq_client = groq_client
        self.model = "gemma2-9b-it" # Fallback/default groq model
    
    async def log_interaction(self, interaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Logs a new interaction by analyzing the text/notes and extracting key fields.
        """
        try:
            notes = interaction_data.get('notes', '')
            hcp_name = interaction_data.get('hcp_name', '')
            
            # Query the RAG Vector DB for background details/context
            rag_context = query_vector_db(notes)
            
            prompt = f"""
            Analyze the following Healthcare Professional (HCP) interaction notes and extract structured details.
            Use the retrieved background details from our RAG database for context where relevant:
            
            BACKGROUND RETRIEVED FROM RAG DATABASE:
            {rag_context}
            
            HCP Name: {hcp_name}
            Notes: {notes}
            
            Return a JSON object with exactly the following keys (do not output any other text or explanation):
            {{
                "summary": "A concise 2-3 sentence summary of the interaction.",
                "sentiment_score": 0.8, // a float between -1.0 (very negative/skeptical) and 1.0 (very positive/enthusiastic)
                "key_insights": ["Insight 1", "Insight 2", ...], // list of 2-4 key takeaways/interests
                "action_items": ["Action 1", "Action 2", ...], // list of 2-4 follow-up tasks
                "products_discussed": ["Product A", "Product B", ...] // list of products mentioned
            }}
            """
            
            chat_completion = self.groq_client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are an expert CRM assistant for life sciences. You must output raw JSON only."},
                    {"role": "user", "content": prompt}
                ],
                model=self.model,
                temperature=0.1,
            )
            
            response_content = chat_completion.choices[0].message.content
            analysis = parse_json_markdown(response_content)
            
            # Map interaction type
            int_type_str = interaction_data.get('interaction_type', 'meeting')
            if isinstance(int_type_str, str):
                int_type_str = int_type_str.lower()
            
            try:
                int_type = InteractionType(int_type_str)
            except ValueError:
                int_type = InteractionType.MEETING
            
            # Create DB Interaction
            interaction = Interaction(
                hcp_id=interaction_data.get('hcp_id', 'HCP_UNKNOWN'),
                hcp_name=interaction_data.get('hcp_name', 'Unknown HCP'),
                hcp_email=interaction_data.get('hcp_email'),
                hcp_phone=interaction_data.get('hcp_phone'),
                hcp_specialty=interaction_data.get('hcp_specialty'),
                interaction_type=int_type,
                notes=notes,
                summary=analysis.get('summary', notes[:200]),
                sentiment_score=analysis.get('sentiment_score', 0.5),
                key_insights=analysis.get('key_insights', []),
                action_items=analysis.get('action_items', []),
                product_discussed=analysis.get('products_discussed', []),
                location=interaction_data.get('location'),
                duration_minutes=interaction_data.get('duration_minutes', 30)
            )
            
            self.db.add(interaction)
            self.db.commit()
            self.db.refresh(interaction)
            
            # Convert to dict response
            return {
                "status": "success",
                "interaction_id": interaction.id,
                "summary": interaction.summary,
                "sentiment_score": interaction.sentiment_score,
                "key_insights": interaction.key_insights,
                "action_items": interaction.action_items,
                "product_discussed": interaction.product_discussed,
                "interaction": {
                    "id": interaction.id,
                    "hcp_id": interaction.hcp_id,
                    "hcp_name": interaction.hcp_name,
                    "hcp_email": interaction.hcp_email,
                    "hcp_phone": interaction.hcp_phone,
                    "hcp_specialty": interaction.hcp_specialty,
                    "interaction_type": interaction.interaction_type.value,
                    "notes": interaction.notes,
                    "summary": interaction.summary,
                    "sentiment_score": interaction.sentiment_score,
                    "key_insights": interaction.key_insights,
                    "action_items": interaction.action_items,
                    "product_discussed": interaction.product_discussed,
                    "location": interaction.location,
                    "duration_minutes": interaction.duration_minutes,
                    "created_at": interaction.created_at.isoformat(),
                    "updated_at": interaction.updated_at.isoformat()
                }
            }
        except Exception as e:
            self.db.rollback()
            return {"status": "error", "message": str(e)}

    async def edit_interaction(self, interaction_id: int, updates: Dict[str, Any]) -> Dict[str, Any]:
        """
        Edits an existing interaction. Re-analyzes notes if notes are updated.
        """
        try:
            interaction = self.db.query(Interaction).filter(Interaction.id == interaction_id).first()
            if not interaction:
                return {"status": "error", "message": "Interaction not found"}
            
            allowed_fields = [
                'notes', 'summary', 'sentiment_score', 
                'key_insights', 'action_items', 'product_discussed',
                'duration_minutes', 'location', 'interaction_type',
                'hcp_email', 'hcp_phone', 'hcp_specialty', 'hcp_name'
            ]
            
            notes_updated = False
            for field, value in updates.items():
                if field in allowed_fields:
                    if field == 'notes' and interaction.notes != value:
                        notes_updated = True
                    if field == 'interaction_type':
                        try:
                            value = InteractionType(value.lower())
                        except ValueError:
                            continue
                    setattr(interaction, field, value)
            
            # If notes changed, re-run AI analysis
            if notes_updated:
                prompt = f"""
                Re-analyze the updated interaction notes for HCP {interaction.hcp_name}:
                Notes: {interaction.notes}
                
                Return a JSON object with exactly:
                {{
                    "summary": "A concise summary",
                    "sentiment_score": 0.5,
                    "key_insights": ["Insight 1", ...],
                    "action_items": ["Action 1", ...],
                    "products_discussed": ["Product A", ...]
                }}
                """
                chat_completion = self.groq_client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": "You are an expert CRM assistant. Return raw JSON only."},
                        {"role": "user", "content": prompt}
                    ],
                    model=self.model,
                    temperature=0.1,
                )
                analysis = parse_json_markdown(chat_completion.choices[0].message.content)
                if analysis:
                    interaction.summary = analysis.get('summary', interaction.summary)
                    interaction.sentiment_score = analysis.get('sentiment_score', interaction.sentiment_score)
                    interaction.key_insights = analysis.get('key_insights', interaction.key_insights)
                    interaction.action_items = analysis.get('action_items', interaction.action_items)
                    interaction.product_discussed = analysis.get('products_discussed', interaction.product_discussed)
            
            interaction.updated_at = datetime.utcnow()
            self.db.commit()
            self.db.refresh(interaction)
            
            return {
                "status": "success",
                "interaction": {
                    "id": interaction.id,
                    "hcp_id": interaction.hcp_id,
                    "hcp_name": interaction.hcp_name,
                    "hcp_email": interaction.hcp_email,
                    "hcp_phone": interaction.hcp_phone,
                    "hcp_specialty": interaction.hcp_specialty,
                    "interaction_type": interaction.interaction_type.value,
                    "notes": interaction.notes,
                    "summary": interaction.summary,
                    "sentiment_score": interaction.sentiment_score,
                    "key_insights": interaction.key_insights,
                    "action_items": interaction.action_items,
                    "product_discussed": interaction.product_discussed,
                    "location": interaction.location,
                    "duration_minutes": interaction.duration_minutes,
                    "created_at": interaction.created_at.isoformat(),
                    "updated_at": interaction.updated_at.isoformat()
                }
            }
        except Exception as e:
            self.db.rollback()
            return {"status": "error", "message": str(e)}

    async def get_hcp_profile(self, hcp_id: str) -> Dict[str, Any]:
        """
        Retrieves all interaction logs for an HCP and generates a composite profile summary using the LLM.
        """
        try:
            interactions = self.db.query(Interaction).filter(Interaction.hcp_id == hcp_id).order_by(Interaction.interaction_date.desc()).all()
            
            profile_data = {
                "hcp_id": hcp_id,
                "interaction_count": len(interactions),
                "last_interaction": None,
                "all_interactions": [],
                "analysis": {}
            }
            
            if not interactions:
                profile_data["analysis"] = {"message": "No previous interactions found."}
                return profile_data
            
            # Populate last interaction details
            last_i = interactions[0]
            profile_data["last_interaction"] = {
                "id": last_i.id,
                "date": last_i.interaction_date.isoformat(),
                "summary": last_i.summary,
                "sentiment_score": last_i.sentiment_score
            }
            
            for i in interactions:
                profile_data["all_interactions"].append({
                    "id": i.id,
                    "date": i.interaction_date.isoformat(),
                    "summary": i.summary,
                    "notes": i.notes,
                    "type": i.interaction_type.value,
                    "sentiment_score": i.sentiment_score,
                    "products": i.product_discussed
                })
            
            # Generate summary profile using LLM
            history_summary = "\n".join([
                f"- {i.interaction_date.date()} ({i.interaction_type.value}): {i.summary or i.notes[:100]}"
                for i in interactions[:5]
            ])
            
            prompt = f"""
            Analyze the following interaction history of HCP '{hcp_id}' and create a consolidated profile.
            
            History:
            {history_summary}
            
            Return a JSON object with exactly:
            {{
                "preferred_channels": ["meeting", "email", ...], // list of preferred communication channels based on frequency & sentiment
                "key_interests": ["Cardiology", "Clinical Trial results", ...], // key topics or product types the HCP is interested in
                "sentiment_trend": "Increasingly positive / Mixed / Stable", // description of the trend
                "recommended_approach": "A short advice sentence on how to approach this HCP in the next meeting."
            }}
            """
            
            chat_completion = self.groq_client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are a CRM profile builder. Return raw JSON only."},
                    {"role": "user", "content": prompt}
                ],
                model=self.model,
                temperature=0.1,
            )
            
            analysis = parse_json_markdown(chat_completion.choices[0].message.content)
            profile_data["analysis"] = analysis
            return profile_data
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def schedule_follow_up(self, interaction_id: int, suggested_date: Optional[str] = None) -> Dict[str, Any]:
        """
        Recommends scheduling follow-up activities.
        """
        try:
            interaction = self.db.query(Interaction).filter(Interaction.id == interaction_id).first()
            if not interaction:
                return {"status": "error", "message": "Interaction not found"}
            
            prompt = f"""
            Based on this HCP interaction:
            HCP Name: {interaction.hcp_name}
            Notes: {interaction.notes}
            Key Insights: {interaction.key_insights}
            Action Items: {interaction.action_items}
            
            Recommend:
            1. An optimal follow-up date offset (e.g. 7 days, 14 days, etc., and why)
            2. Specific suggested topics or questions for the next interaction
            3. Priority level (high/medium/low)
            
            Return a JSON object with exactly:
            {{
                "optimal_days_offset": 14,
                "reasoning": "Explain why this timing is recommended based on notes.",
                "suggested_topics": ["Topic A", "Topic B"],
                "priority": "high" // or "medium" or "low"
            }}
            """
            
            chat_completion = self.groq_client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are a CRM scheduler. Return raw JSON only."},
                    {"role": "user", "content": prompt}
                ],
                model=self.model,
                temperature=0.1,
            )
            
            recommendations = parse_json_markdown(chat_completion.choices[0].message.content)
            
            offset_days = recommendations.get("optimal_days_offset", 14)
            if not isinstance(offset_days, int):
                offset_days = 14
            
            calc_date = datetime.utcnow() + timedelta(days=offset_days)
            final_date = suggested_date or calc_date.date().isoformat()
            
            follow_up = {
                "interaction_id": interaction_id,
                "scheduled_date": final_date,
                "topics": recommendations.get("suggested_topics", []),
                "priority": recommendations.get("priority", "medium"),
                "reasoning": recommendations.get("reasoning", ""),
                "status": "scheduled"
            }
            
            return {
                "status": "success",
                "follow_up": follow_up
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def analyze_sentiment(self, interaction_id: int) -> Dict[str, Any]:
        """
        Deep analysis of interaction sentiment and engagement.
        """
        try:
            interaction = self.db.query(Interaction).filter(Interaction.id == interaction_id).first()
            if not interaction:
                return {"status": "error", "message": "Interaction not found"}
            
            prompt = f"""
            Perform a detailed sentiment analysis on this HCP interaction:
            Notes: {interaction.notes}
            
            Return a JSON object with exactly:
            {{
                "overall_sentiment": 0.6, // float between -1.0 and 1.0
                "emotional_indicators": ["interested", "skeptical of price", ...],
                "engagement_level": 8, // integer scale from 1 to 10
                "potential_barriers": ["cost", "lack of clinical trials information", ...],
                "recommendations": ["provide efficacy documentation", ...]
            }}
            """
            
            chat_completion = self.groq_client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are an expert NLP sentiment analyzer. Return raw JSON only."},
                    {"role": "user", "content": prompt}
                ],
                model=self.model,
                temperature=0.1,
            )
            
            analysis = parse_json_markdown(chat_completion.choices[0].message.content)
            
            # Update database
            if "overall_sentiment" in analysis:
                interaction.sentiment_score = analysis["overall_sentiment"]
                self.db.commit()
            
            return {
                "status": "success",
                "interaction_id": interaction_id,
                "sentiment_details": analysis
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}
