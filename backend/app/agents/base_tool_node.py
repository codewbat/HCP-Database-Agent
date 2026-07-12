from abc import ABC, abstractmethod
from typing import Dict, Any, List
from app.agents.state import AgentState, ToolLevel
import time
import asyncio

class BaseToolNode(ABC):
    """Base class for all tool nodes with hierarchy support"""
    
    def __init__(self, db, groq_client, llm):
        self.db = db
        self.groq_client = groq_client
        self.llm = llm
        self.node_level = None
        self.parent_tool = None
        self.sub_nodes = []
    
    @abstractmethod
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        """Execute the node logic"""
        pass
    
    @abstractmethod
    async def validate_input(self, input_data: Dict) -> bool:
        """Validate input before execution"""
        pass
    
    @abstractmethod
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        """Handle errors gracefully"""
        pass
    
    async def run_with_retry(self, state: AgentState, node_data: Dict, max_retries: int = 3):
        """Execute with retry logic"""
        node_name = self.__class__.__name__
        print(f"\n[TOOL LEVEL] === STARTING: {node_name} ===")
        
        for attempt in range(max_retries):
            try:
                start_time = time.time()
                
                # Validate input
                if not await self.validate_input(node_data):
                    print(f"[TOOL LEVEL] [FAIL] {node_name} - Input validation failed on attempt {attempt + 1}")
                    return {
                        'status': 'failed',
                        'error': 'Input validation failed',
                        'attempt': attempt + 1
                    }
                
                # Execute
                print(f"[TOOL LEVEL] [RUN] {node_name} - Executing level logic (attempt {attempt + 1})...")
                result = await self.execute(state, node_data)
                
                # Add metadata
                duration = time.time() - start_time
                result['processing_time'] = duration
                result['attempt'] = attempt + 1
                result['node_level'] = self.node_level
                
                print(f"[TOOL LEVEL] [SUCCESS] {node_name} completed in {duration:.3f}s with status: {result.get('status', 'success')}")
                return result
                
            except Exception as e:
                print(f"[TOOL LEVEL] [ERROR] {node_name} failed on attempt {attempt + 1}: {e}")
                if attempt == max_retries - 1:
                    return await self.handle_error(e, state)
                
                # Wait before retry (exponential backoff)
                await asyncio.sleep(2 ** attempt)
        
        return {
            'status': 'failed',
            'error': 'Max retries exceeded'
        }
