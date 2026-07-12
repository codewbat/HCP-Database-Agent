import json
import re
import os
from typing import Dict, List, Any, Optional
from langchain_groq import ChatGroq

from app.agents.state import AgentState
from app.agents.tools.log_interaction import LogInteractionTool
from app.agents.tools.edit_interaction import EditInteractionTool
from app.agents.tools.dashboard_summary import DashboardSummaryTool
from app.agents.tools.search_interactions import SearchInteractionsTool
from app.agents.tools.followup_generator import FollowupGeneratorTool
from app.agents.rag import HCPVectorStore
from app.agents.llm_fallback import FallbackChatGroq

from app.agents.utils import parse_json_markdown

class ToolRegistry:
    """Registry for all tools with hierarchical structure"""
    
    def __init__(self, db, groq_client, llm, vector_store):
        self.db = db
        self.groq_client = groq_client
        self.llm = llm
        self.vector_store = vector_store
        
        # Initialize all tools
        self.tools = {
            'log_interaction': LogInteractionTool(db, groq_client, llm, vector_store),
            'edit_interaction': EditInteractionTool(db, groq_client, llm, vector_store),
            'dashboard_summary': DashboardSummaryTool(db, groq_client, llm, vector_store),
            'search_interactions': SearchInteractionsTool(db, groq_client, llm, vector_store),
            'followup_generator': FollowupGeneratorTool(db, groq_client, llm, vector_store)
        }
    
    async def execute_tool(self, tool_name: str, state: AgentState, data: Dict) -> Dict:
        """Execute a tool with its hierarchy"""
        
        if tool_name not in self.tools:
            return {
                'status': 'failed',
                'error': f"Tool '{tool_name}' not found"
            }
        
        tool = self.tools[tool_name]
        return await tool.execute(state, data)


class HCPTools:
    """Compatibility wrapper that exposes endpoints matching the original HCPTools interface"""
    
    def __init__(self, db, groq_client):
        self.db = db
        self.groq_client = groq_client
        api_key = os.getenv("GROQ_KEY") or os.getenv("GROQ_API_KEY") or ""
        self.llm = FallbackChatGroq(
            api_key=api_key,
            temperature=0.3
        )
        self.vector_store = HCPVectorStore()
        self.registry = ToolRegistry(db, groq_client, self.llm, self.vector_store)
        
    async def log_interaction(self, interaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """Wrapper for hierarchical LogInteractionTool"""
        # Execute tool with empty state
        state = {
            'messages': [],
            'user_input': '',
            'parsed_intent': '',
            'active_tool': 'log_interaction',
            'tool_hierarchy': {},
            'tool_states': {},
            'execution_path': [],
            'current_depth': 0,
            'max_depth': 5,
            'interaction_data': {},
            'final_output': {},
            'execution_summary': {}
        }
        res = await self.registry.execute_tool('log_interaction', state, interaction_data)
        if res.get('status') == 'success':
            return {
                'status': 'success',
                'interaction': res.get('output_data')
            }
        return {'status': 'error', 'message': res.get('error', 'Unknown error')}

    async def edit_interaction(self, interaction_id: int, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Wrapper for hierarchical EditInteractionTool"""
        state = {
            'messages': [],
            'user_input': '',
            'parsed_intent': '',
            'active_tool': 'edit_interaction',
            'tool_hierarchy': {},
            'tool_states': {},
            'execution_path': [],
            'current_depth': 0,
            'max_depth': 5,
            'interaction_data': {},
            'final_output': {},
            'execution_summary': {}
        }
        payload = {'id': interaction_id, 'updates': updates}
        res = await self.registry.execute_tool('edit_interaction', state, payload)
        if res.get('status') == 'success':
            return {
                'status': 'success',
                'interaction': res.get('output_data')
            }
        return {'status': 'error', 'message': res.get('error', 'Unknown error')}

    async def get_hcp_profile(self, hcp_id: str) -> Dict[str, Any]:
        """Gets profile history based on database records and LLM synthesis"""
        # Direct DB profile analysis logic
        from app.models.interaction import Interaction
        interactions = self.db.query(Interaction).filter(Interaction.hcp_id == hcp_id).all()
        if not interactions:
            return {"hcp_id": hcp_id, "interaction_count": 0, "analysis": {"message": "No previous interactions found."}}
            
        history_summary = "\n".join([f"- {i.interaction_date}: {i.summary or i.notes[:100]}" for i in interactions[:5]])
        prompt = f"Analyze the following HCP history and create a profile:\n{history_summary}"
        resp = await asyncio.to_thread(self.llm.invoke, prompt)
        return {
            "hcp_id": hcp_id,
            "interaction_count": len(interactions),
            "analysis": {"summary": resp.content}
        }

    async def schedule_follow_up(self, interaction_id: int, suggested_date: Optional[str] = None) -> Dict[str, Any]:
        """Wrapper for hierarchical FollowupGeneratorTool"""
        from app.models.interaction import Interaction
        interaction = self.db.query(Interaction).filter(Interaction.id == interaction_id).first()
        if not interaction:
            return {'status': 'error', 'message': 'Interaction not found'}
            
        state = {
            'messages': [],
            'user_input': '',
            'parsed_intent': '',
            'active_tool': 'followup_generator',
            'tool_hierarchy': {},
            'tool_states': {},
            'execution_path': [],
            'current_depth': 0,
            'max_depth': 5,
            'interaction_data': {},
            'final_output': {},
            'execution_summary': {}
        }
        res = await self.registry.execute_tool('followup_generator', state, {'notes': interaction.notes})
        if res.get('status') == 'success':
            out = res.get('output_data', {})
            return {
                'status': 'success',
                'follow_up': {
                    'interaction_id': interaction_id,
                    'scheduled_date': suggested_date or '14 days offset',
                    'priority': out.get('priority', 'medium'),
                    'tasks': out.get('tasks', [])
                }
            }
        return {'status': 'error', 'message': res.get('error', 'Unknown error')}

    async def analyze_sentiment(self, interaction_id: int) -> Dict[str, Any]:
        """Deep analysis of interaction sentiment and engagement"""
        from app.models.interaction import Interaction
        interaction = self.db.query(Interaction).filter(Interaction.id == interaction_id).first()
        if not interaction:
            return {'status': 'error', 'message': 'Interaction not found'}
            
        prompt = f"Perform deep sentiment analysis on: {interaction.notes}"
        resp = await asyncio.to_thread(self.llm.invoke, prompt)
        return {
            'status': 'success',
            'interaction_id': interaction_id,
            'sentiment_details': {'raw_sentiment_analysis': resp.content}
        }
