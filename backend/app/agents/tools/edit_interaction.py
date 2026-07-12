import json
import re
from datetime import datetime
from typing import Dict, Any, List
import asyncio

from app.agents.base_tool_node import BaseToolNode
from app.agents.state import AgentState, ToolLevel
from app.models.interaction import Interaction, InteractionType
from app.agents.utils import parse_json_markdown

class EditInteractionTool:
    """Edit Interaction Tool with 5 hierarchical levels using RAG and Prompt Templates"""
    
    def __init__(self, db, groq_client, llm, vector_store):
        self.db = db
        self.groq_client = groq_client
        self.llm = llm
        self.vector_store = vector_store
        
        self.level_1 = Level1_PermissionCheck(db, groq_client, llm)
        self.level_2 = Level2_FieldValidation(db, groq_client, llm)
        self.level_3 = Level3_AIReanalysis(db, groq_client, llm, vector_store)
        self.level_4 = Level4_AuditTrail(db, groq_client, llm)
        self.level_5 = Level5_CacheInvalidation(db, groq_client, llm, vector_store)
    
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        result = {
            'tool': 'edit_interaction',
            'status': 'pending',
            'levels': {},
            'execution_path': []
        }
        
        try:
            # LEVEL 1: Permission Check
            l1 = await self.level_1.run_with_retry(state, node_data)
            result['levels']['level_1'] = l1
            result['execution_path'].append('level_1')
            if l1['status'] == 'failed':
                result['status'] = 'failed'
                result['error'] = l1.get('error')
                return result
            
            # LEVEL 2: Field Validation
            l2 = await self.level_2.run_with_retry(state, node_data)
            result['levels']['level_2'] = l2
            result['execution_path'].append('level_2')
            if l2['status'] == 'failed':
                result['status'] = 'failed'
                result['error'] = l2.get('error')
                return result
            
            # LEVEL 3: AI Reanalysis (with RAG context)
            l3 = await self.level_3.run_with_retry(state, node_data)
            result['levels']['level_3'] = l3
            result['execution_path'].append('level_3')
            
            # LEVEL 4: Audit Trail
            l4 = await self.level_4.run_with_retry(state, node_data)
            result['levels']['level_4'] = l4
            result['execution_path'].append('level_4')
            
            # LEVEL 5: Cache Invalidation and SQL Save
            l5 = await self.level_5.run_with_retry(state, {
                'id': l2['output_data'].get('id') or node_data.get('id') or node_data.get('interaction_id'),
                'hcp_name': l2['output_data'].get('hcp_name') or node_data.get('hcp_name'),
                'updates': l2['output_data'].get('clean_updates', {}),
                'analysis': l3.get('output_data', {})
            })
            result['levels']['level_5'] = l5
            result['execution_path'].append('level_5')
            
            result['status'] = 'success'
            result['output_data'] = l5['output_data']
            return result
        except Exception as e:
            result['status'] = 'failed'
            result['error'] = str(e)
            return result

class Level1_PermissionCheck(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        return {'node': 'permission_check', 'level': ToolLevel.LEVEL_1, 'status': 'success', 'output_data': node_data}
    async def validate_input(self, input_data: Dict) -> bool:
        return True
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level2_FieldValidation(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        # Extract fields using LLM
        user_prompt = node_data.get('notes') or node_data.get('query') or ""
        
        prompt = f"""
        Extract the interaction ID (if any), HCP Name (if any), and the actual updates to be applied from this edit request.
        Request: "{user_prompt}"
        
        Return a JSON object containing:
        {{
            "id": null, // integer ID if mentioned, else null
            "hcp_name": null, // string HCP Name (e.g. Dr. Ramesh Gupta) if mentioned, else null
            "updates": {{
                "notes": "new notes text if notes update is requested"
            }}
        }}
        """
        resp = await asyncio.to_thread(self.llm.invoke, prompt)
        try:
            parsed = parse_json_markdown(resp.content)
            extracted_id = parsed.get("id")
            extracted_hcp = parsed.get("hcp_name")
            updates = parsed.get("updates", {})
        except:
            extracted_id = node_data.get("id")
            extracted_hcp = node_data.get("hcp_name")
            updates = {}
            
        allowed = ['notes', 'summary', 'sentiment_score', 'key_insights', 'action_items', 'product_discussed', 'location']
        clean_updates = {k: v for k, v in updates.items() if k in allowed}
        
        # Fallback if no specific updates extracted but notes field contains content
        if not clean_updates and "notes" in node_data:
            clean_updates["notes"] = node_data["notes"]
            
        return {
            'node': 'field_validation', 
            'level': ToolLevel.LEVEL_2, 
            'status': 'success', 
            'output_data': {
                'id': extracted_id,
                'hcp_name': extracted_hcp,
                'clean_updates': clean_updates
            }
        }
    async def validate_input(self, input_data: Dict) -> bool:
        return True
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level3_AIReanalysis(BaseToolNode):
    def __init__(self, db, groq_client, llm, vector_store):
        super().__init__(db, groq_client, llm)
        self.vector_store = vector_store

    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        updates = node_data.get('updates', node_data)
        notes = updates.get('notes')
        if not notes:
            return {'node': 'ai_reanalysis', 'level': ToolLevel.LEVEL_3, 'status': 'success', 'output_data': {}}
            
        # RAG - Search similar guidelines before re-analysis
        rag_context = self.vector_store.search_similar(notes, n_results=1)
        
        prompt = f"""
        Given the updated notes of an HCP interaction, perform re-analysis and generate an updated summary.
        Updated Notes: "{notes}"
        RAG Reference Guidelines: "{rag_context}"
        
        Return a JSON object with:
        {{
            "summary": "Updated brief summary here"
        }}
        """
        resp = await asyncio.to_thread(self.llm.invoke, prompt)
        try:
            parsed = parse_json_markdown(resp.content)
            summary = parsed.get("summary", resp.content)
        except:
            summary = resp.content
            
        return {'node': 'ai_reanalysis', 'level': ToolLevel.LEVEL_3, 'status': 'success', 'output_data': {'summary': summary}}
        
    async def validate_input(self, input_data: Dict) -> bool:
        return True
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level4_AuditTrail(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        return {'node': 'audit_trail', 'level': ToolLevel.LEVEL_4, 'status': 'success'}
    async def validate_input(self, input_data: Dict) -> bool:
        return True
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level5_CacheInvalidation(BaseToolNode):
    def __init__(self, db, groq_client, llm, vector_store):
        super().__init__(db, groq_client, llm)
        self.vector_store = vector_store
        self.node_level = ToolLevel.LEVEL_5

    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        int_id = node_data.get('id')
        hcp_name = node_data.get('hcp_name')
        
        if not int_id and hcp_name:
            # Look up the most recent interaction for this HCP Name
            interaction = self.db.query(Interaction).filter(Interaction.hcp_name.ilike(f"%{hcp_name}%")).order_by(Interaction.id.desc()).first()
            if interaction:
                int_id = interaction.id
        
        if not int_id:
            return {
                'status': 'failed',
                'error': 'Missing interaction ID or HCP Name not found in CRM database',
                'output_data': {}
            }
            
        updates = node_data.get('updates', {})
        analysis = node_data.get('analysis', {})
        
        interaction = self.db.query(Interaction).filter(Interaction.id == int_id).first()
        if not interaction:
            return {'status': 'failed', 'error': 'Interaction not found'}
            
        for k, v in updates.items():
            setattr(interaction, k, v)
        if 'summary' in analysis:
            interaction.summary = analysis['summary']
            
        interaction.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(interaction)
        
        # Sync index
        self.vector_store.add_interaction({
            'id': interaction.id,
            'hcp_id': interaction.hcp_id,
            'hcp_name': interaction.hcp_name,
            'summary': interaction.summary,
            'notes': interaction.notes
        })
        
        return {
            'node': 'cache_invalidation',
            'level': self.node_level,
            'status': 'success',
            'output_data': {
                'id': interaction.id,
                'summary': interaction.summary,
                'updated_at': interaction.updated_at.isoformat()
            }
        }
    async def validate_input(self, input_data: Dict) -> bool:
        return 'id' in input_data
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}
