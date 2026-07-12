import json
from typing import Dict, Any, List
import asyncio

from app.agents.base_tool_node import BaseToolNode
from app.agents.state import AgentState, ToolLevel
from app.agents.utils import parse_json_markdown

class SearchInteractionsTool:
    """Search Tool with 5 levels using RAG and Prompt Templates"""
    
    def __init__(self, db, groq_client, llm, vector_store):
        self.db = db
        self.groq_client = groq_client
        self.llm = llm
        self.vector_store = vector_store
        
        self.level_1 = Level1_QueryParsing(db, groq_client, llm)
        self.level_2 = Level2_VectorSearch(db, groq_client, llm, vector_store)
        self.level_3 = Level3_FilterApplication(db, groq_client, llm)
        self.level_4 = Level4_ResultRanking(db, groq_client, llm)
        self.level_5 = Level5_ContextGeneration(db, groq_client, llm)
        
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        result = {
            'tool': 'search_interactions',
            'status': 'pending',
            'levels': {},
            'execution_path': []
        }
        try:
            # LEVEL 1: Query Parsing with Prompt Template
            l1 = await self.level_1.run_with_retry(state, node_data)
            result['levels']['level_1'] = l1
            result['execution_path'].append('level_1')
            
            # LEVEL 2: Vector Search (RAG)
            l2 = await self.level_2.run_with_retry(state, l1['output_data'])
            result['levels']['level_2'] = l2
            result['execution_path'].append('level_2')
            
            # LEVEL 3: Filter Application
            l3 = await self.level_3.run_with_retry(state, l2['output_data'])
            result['levels']['level_3'] = l3
            result['execution_path'].append('level_3')
            
            # LEVEL 4: Result Ranking
            l4 = await self.level_4.run_with_retry(state, l3['output_data'])
            result['levels']['level_4'] = l4
            result['execution_path'].append('level_4')
            
            # LEVEL 5: Context Generation with Prompt Template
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

class Level1_QueryParsing(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        query = node_data.get('query', '')
        
        prompt = f"""
        Extract the core search entity and keywords from this CRM search query.
        Query: "{query}"
        
        Return a JSON object with:
        {{
            "clean_query": "extracted core keywords",
            "filters": {{
                "hcp_name": "Ramesh Gupta" // if named, else null
            }}
        }}
        """
        resp = await asyncio.to_thread(self.llm.invoke, prompt)
        try:
            from app.agents.tools import parse_json_markdown
            parsed = parse_json_markdown(resp.content)
            clean_query = parsed.get("clean_query", query)
            filters = parsed.get("filters", {})
        except:
            clean_query = query
            filters = {}
            
        return {
            'node': 'query_parsing', 
            'level': ToolLevel.LEVEL_1, 
            'status': 'success', 
            'output_data': {'clean_query': clean_query, 'filters': filters}
        }
        
    async def validate_input(self, input_data: Dict) -> bool:
        return 'query' in input_data
        
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level2_VectorSearch(BaseToolNode):
    def __init__(self, db, groq_client, llm, vector_store):
        super().__init__(db, groq_client, llm)
        self.vector_store = vector_store

    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        clean_query = node_data.get('clean_query', '')
        # Perform RAG semantic vector search
        results = self.vector_store.search_similar(clean_query, n_results=5)
        
        if not results:
            results = [{'text': 'No matching interactions found', 'metadata': {}}]
            
        node_data['results'] = results
        return {'node': 'vector_search', 'level': ToolLevel.LEVEL_2, 'status': 'success', 'output_data': node_data}
        
    async def validate_input(self, input_data: Dict) -> bool:
        return True
        
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level3_FilterApplication(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        # Fetch metadata filters if any
        return {'node': 'filter_application', 'level': ToolLevel.LEVEL_3, 'status': 'success', 'output_data': node_data}
        
    async def validate_input(self, input_data: Dict) -> bool:
        return True
        
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level4_ResultRanking(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        return {'node': 'result_ranking', 'level': ToolLevel.LEVEL_4, 'status': 'success', 'output_data': node_data}
        
    async def validate_input(self, input_data: Dict) -> bool:
        return True
        
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level5_ContextGeneration(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        results = node_data.get('results', '')
        query = node_data.get('clean_query', '')
        
        prompt = f"""
        Given the raw vector search results matching the query "{query}":
        "{results}"
        
        Format and summarize these matches for the CRM search interface.
        
        Rules:
        - Divide the results into two clear sections:
          1. **Logged CRM Interactions (Saved Meetings)**: Meetings logged with Doctors like Dr. Ramesh Gupta or Dr. Rahul Kumar.
          2. **Product Catalog & Reference Guidelines (RAG Docs)**: Static guidelines like standard tiers (Basic, Professional, Enterprise, Prodo-X Healthcare tier pricing).
        - If a match is standard pricing data (e.g. "Basic: $199/month, Professional: $399/month"), clearly label it as a static "Reference Guideline / Product Catalog Tier" and explain that this is retrieved from the product pricing manual, not a specific meeting log.
        - DO NOT output long divider lines composed of repeating characters like equal signs (e.g. "=====") or hyphens. Keep all lines responsive and clean.
        """
        resp = await asyncio.to_thread(self.llm.invoke, prompt)
        return {
            'node': 'context_generation', 
            'level': ToolLevel.LEVEL_5, 
            'status': 'success', 
            'output_data': {'search_matches': resp.content}
        }
        
    async def validate_input(self, input_data: Dict) -> bool:
        return True
        
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}
