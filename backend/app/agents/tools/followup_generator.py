import json
from typing import Dict, Any, List
import asyncio

from app.agents.base_tool_node import BaseToolNode
from app.agents.state import AgentState, ToolLevel
from app.agents.utils import parse_json_markdown

class FollowupGeneratorTool:
    """Follow-up Generator Tool with 5 levels using RAG and Prompt Templates"""
    
    def __init__(self, db, groq_client, llm, vector_store):
        self.db = db
        self.groq_client = groq_client
        self.llm = llm
        self.vector_store = vector_store
        
        self.level_1 = Level1_PriorityDetection(db, groq_client, llm, vector_store)
        self.level_2 = Level2_TaskBreakdown(db, groq_client, llm, vector_store)
        self.level_3 = Level3_TimelineGeneration(db, groq_client, llm, vector_store)
        self.level_4 = Level4_ResourceAssignment(db, groq_client, llm)
        self.level_5 = Level5_NotificationSetup(db, groq_client, llm)
        
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        result = {
            'tool': 'followup_generator',
            'status': 'pending',
            'levels': {},
            'execution_path': []
        }
        try:
            # LEVEL 1: Priority Detection with RAG
            l1 = await self.level_1.run_with_retry(state, node_data)
            result['levels']['level_1'] = l1
            result['execution_path'].append('level_1')
            
            # LEVEL 2: Task Breakdown with RAG
            l2 = await self.level_2.run_with_retry(state, l1['output_data'])
            result['levels']['level_2'] = l2
            result['execution_path'].append('level_2')
            
            # LEVEL 3: Timeline Generation
            l3 = await self.level_3.run_with_retry(state, l2['output_data'])
            result['levels']['level_3'] = l3
            result['execution_path'].append('level_3')
            
            # LEVEL 4: Resource Assignment
            l4 = await self.level_4.run_with_retry(state, l3['output_data'])
            result['levels']['level_4'] = l4
            result['execution_path'].append('level_4')
            
            # LEVEL 5: Notification Setup
            l5 = await self.level_5.run_with_retry(state, l4['output_data'])
            result['levels']['level_5'] = l5
            result['execution_path'].append('level_5')
            
            result['status'] = 'success'
            result['output_data'] = l5['output_data']
            return result
        except Exception as e:
            result['status'] = 'failed'
            result['error'] = str(e)
            return result

class Level1_PriorityDetection(BaseToolNode):
    def __init__(self, db, groq_client, llm, vector_store):
        super().__init__(db, groq_client, llm)
        self.vector_store = vector_store

    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        notes = node_data.get('notes', '')
        
        # RAG - Search standard compliance and priority rules
        rag_context = self.vector_store.search_similar(notes, n_results=1)
        
        prompt = f"""
        Analyze the following HCP meeting notes and determine the priority level of the follow-up actions.
        HCP Notes: "{notes}"
        RAG Database Guidelines: "{rag_context}"
        
        Return a JSON object with:
        {{
            "priority": "high" // or "medium", "low"
        }}
        """
        resp = await asyncio.to_thread(self.llm.invoke, prompt)
        try:
            from app.agents.tools import parse_json_markdown
            parsed = parse_json_markdown(resp.content)
            priority = parsed.get("priority", "medium")
        except:
            priority = "medium"
            
        return {
            'node': 'priority_detection', 
            'level': ToolLevel.LEVEL_1, 
            'status': 'success', 
            'output_data': {'notes': notes, 'priority': priority, 'rag_context': rag_context}
        }
        
    async def validate_input(self, input_data: Dict) -> bool:
        return 'notes' in input_data
        
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level2_TaskBreakdown(BaseToolNode):
    def __init__(self, db, groq_client, llm, vector_store):
        super().__init__(db, groq_client, llm)
        self.vector_store = vector_store

    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        notes = node_data.get('notes', '')
        rag_context = node_data.get('rag_context', '')
        priority = node_data.get('priority', 'medium')
        
        prompt = f"""
        Given the following HCP notes and guidelines, break down the necessary follow-up tasks.
        HCP Notes: "{notes}"
        RAG Guidelines: "{rag_context}"
        Priority: {priority}
        
        Return a JSON object with:
        {{
            "tasks": [
                "Detailed task 1",
                "Detailed task 2"
            ]
        }}
        """
        resp = await asyncio.to_thread(self.llm.invoke, prompt)
        try:
            parsed = parse_json_markdown(resp.content)
            tasks = parsed.get("tasks", [])
            if not tasks or len(tasks) == 0:
                tasks = [
                    "Schedule follow-up with HCP",
                    "Prepare compliance documentation",
                    "Review product pricing with team"
                ]
        except:
            tasks = [
                "Schedule follow-up with HCP",
                "Prepare compliance documentation",
                "Review product pricing with team"
            ]
            
        node_data['tasks'] = tasks
        return {'node': 'task_breakdown', 'level': ToolLevel.LEVEL_2, 'status': 'success', 'output_data': node_data}
        
    async def validate_input(self, input_data: Dict) -> bool:
        return 'notes' in input_data
        
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level3_TimelineGeneration(BaseToolNode):
    def __init__(self, db, groq_client, llm, vector_store):
        super().__init__(db, groq_client, llm)
        self.vector_store = vector_store

    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        notes = node_data.get('notes', '')
        priority = node_data.get('priority', 'medium')
        rag_context = node_data.get('rag_context', '')
        
        prompt = f"""
        Determine the appropriate timeline for this follow-up based on priority and notes.
        HCP Notes: "{notes}"
        Priority: {priority}
        RAG Guidelines: "{rag_context}"
        
        Return a JSON object with:
        {{
            "timeline": "7 days" // or "14 days", "48 hours", etc.
        }}
        """
        resp = await asyncio.to_thread(self.llm.invoke, prompt)
        try:
            from app.agents.tools import parse_json_markdown
            parsed = parse_json_markdown(resp.content)
            timeline = parsed.get("timeline", "14 days")
        except:
            timeline = "14 days"
            
        node_data['timeline'] = timeline
        return {'node': 'timeline_generation', 'level': ToolLevel.LEVEL_3, 'status': 'success', 'output_data': node_data}
        
    async def validate_input(self, input_data: Dict) -> bool:
        return True
        
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level4_ResourceAssignment(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        node_data['assignee'] = "primary_rep"
        return {'node': 'resource_assignment', 'level': ToolLevel.LEVEL_4, 'status': 'success', 'output_data': node_data}
        
    async def validate_input(self, input_data: Dict) -> bool:
        return True
        
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level5_NotificationSetup(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        node_data['notification_triggered'] = True
        
        # Check if an HCP is mentioned in the notes/query
        notes = node_data.get('notes', '')
        prompt = f"""
        Extract the HCP name (if any doctor or clinic name is mentioned, e.g. Dr. Rahul Kumar) from this follow-up request.
        Request: "{notes}"
        
        Return a JSON object containing:
        {{
            "hcp_name": null // string HCP Name if mentioned, else null
        }}
        """
        resp = await asyncio.to_thread(self.llm.invoke, prompt)
        try:
            parsed = parse_json_markdown(resp.content)
            hcp_name = parsed.get("hcp_name")
        except:
            hcp_name = None
            
        if hcp_name:
            from app.models.interaction import Interaction
            interaction = self.db.query(Interaction).filter(Interaction.hcp_name.ilike(f"%{hcp_name}%")).order_by(Interaction.id.desc()).first()
            if interaction:
                new_tasks = node_data.get('tasks', [])
                existing = interaction.action_items or []
                if not isinstance(existing, list):
                    existing = [existing]
                # Combine tasks without duplicates
                combined = existing + [t for t in new_tasks if t not in existing]
                interaction.action_items = combined
                self.db.commit()
                node_data['updated_interaction_id'] = interaction.id
                
                # Expose full interaction data to form binding on the frontend
                node_data['hcp_name'] = interaction.hcp_name
                node_data['hcp_id'] = interaction.hcp_id
                node_data['hcp_specialty'] = interaction.hcp_specialty
                node_data['interaction_type'] = interaction.interaction_type.value
                node_data['notes'] = interaction.notes
                node_data['sentiment_score'] = interaction.sentiment_score
                node_data['key_insights'] = interaction.key_insights
                node_data['action_items'] = interaction.action_items
                node_data['location'] = interaction.location
                
        return {'node': 'notification_setup', 'level': ToolLevel.LEVEL_5, 'status': 'success', 'output_data': node_data}
        
    async def validate_input(self, input_data: Dict) -> bool:
        return True
        
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}
