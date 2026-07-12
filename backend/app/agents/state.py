from typing import TypedDict, Annotated, List, Dict, Any, Optional
from langgraph.graph.message import add_messages
from enum import Enum

class ToolLevel(str, Enum):
    LEVEL_1 = "input_validation"
    LEVEL_2 = "processing"
    LEVEL_3 = "analysis"
    LEVEL_4 = "generation"
    LEVEL_5 = "persistence"

class ToolNodeState(TypedDict):
    """State for each tool node"""
    node_id: str
    node_level: ToolLevel
    parent_tool: str
    status: str  # pending, running, completed, failed
    input_data: Dict[str, Any]
    output_data: Dict[str, Any]
    errors: List[str]
    processing_time: float
    retry_count: int

class AgentState(TypedDict):
    """Enhanced agent state with tool hierarchy"""
    
    # Base state
    messages: Annotated[list, add_messages]
    user_input: str
    parsed_intent: str
    
    # Tool hierarchy tracking
    active_tool: str
    active_node_level: ToolLevel
    tool_hierarchy: Dict[str, List[ToolNodeState]]
    
    # Multi-level tool states
    tool_states: Dict[str, Dict[str, Any]]
    
    # Execution tracking
    execution_path: List[str]
    current_depth: int
    max_depth: int
    
    # Data payloads passed between nodes
    interaction_data: Dict[str, Any]
    
    # Results
    final_output: Dict[str, Any]
    execution_summary: Dict[str, Any]
