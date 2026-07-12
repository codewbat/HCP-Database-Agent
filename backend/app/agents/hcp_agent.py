import os
import json
import time
import asyncio
from typing import TypedDict, Annotated, List, Dict, Any, Optional
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from sqlalchemy.orm import Session
import groq
from langchain_groq import ChatGroq

from app.agents.state import AgentState, ToolLevel
from app.agents.tools import ToolRegistry, parse_json_markdown
from app.agents.rag import HCPVectorStore
from app.agents.llm_fallback import FallbackChatGroq

class HCPAgent:
    def __init__(self, db: Session):
        self.db = db
        self.groq_api_key = os.getenv("GROQ_API_KEY", "")
        self.groq_client = groq.Groq(api_key=self.groq_api_key)
        self.llm = FallbackChatGroq(
            api_key=self.groq_api_key,
            temperature=0.3
        )
        
        # Initialize RAG
        self.vector_store = HCPVectorStore()
        
        # Initialize tool registry
        self.tool_registry = ToolRegistry(db, self.groq_client, self.llm, self.vector_store)
        
        # Build workflow
        self.workflow = self._build_workflow()
        self.agent = self.workflow.compile()
    
    def _build_workflow(self):
        workflow = StateGraph(AgentState)
        
        # Add nodes
        workflow.add_node("entry", self.entry_node)
        workflow.add_node("classify", self.classify_node)
        workflow.add_node("route_to_tool", self.route_to_tool_node)
        workflow.add_node("execute_tool", self.execute_tool_node)
        workflow.add_node("aggregate", self.aggregate_node)
        workflow.add_node("response", self.response_node)
        
        # Set entry point
        workflow.set_entry_point("entry")
        
        # Add edges
        workflow.add_edge("entry", "classify")
        workflow.add_edge("classify", "route_to_tool")
        workflow.add_edge("route_to_tool", "execute_tool")
        workflow.add_edge("execute_tool", "aggregate")
        workflow.add_edge("aggregate", "response")
        workflow.add_edge("response", END)
        
        return workflow
    
    async def entry_node(self, state: AgentState) -> AgentState:
        """Process initial entry input and pull previous messages if any"""
        messages = state.get("messages", [])
        user_input = state.get("user_input", "")
        if not user_input and messages:
            user_input = messages[-1].content
            
        state['user_input'] = user_input
        state['current_depth'] = 1
        state['execution_path'] = ['entry']
        return state
    
    async def classify_node(self, state: AgentState) -> AgentState:
        """Classify user intent using LLM"""
        user_input = state.get("user_input", "")
        
        prompt = f"""
        Classify the intent of this HCP CRM message:
        "{user_input}"
        
        Available intents:
        - general (For greetings, introductions, hi, hello, testing, general small talk, or queries that are not actions)
        - log_interaction (To log or record a meeting, phone call, email, or discussion)
        - edit_interaction (To edit, modify, update, or rewrite a logged interaction)
        - dashboard (To see summaries, stats, dashboard data, charts, metrics, or trends)
        - search (To search, query, find, retrieve or list matching logged interactions)
        - followup (To schedule, generate, track follow-ups, timeline or notifications)
        
        Return a JSON object with exactly:
        {{
            "intent": "log_interaction" // or other matching key
        }}
        """
        
        print(f"\n[AGENT] === STEP 1: Classifying User Input ===")
        user_msg = state.get("user_input", "")
        print(f"[AGENT] Input Message: '{user_msg}'")
        resp = await asyncio.to_thread(self.llm.invoke, prompt)
        try:
            parsed = parse_json_markdown(resp.content)
            intent = parsed.get("intent", "log_interaction")
        except:
            intent = "log_interaction"
            
        print(f"[AGENT] [SUCCESS] Classified Intent: '{intent}'")
        state['parsed_intent'] = intent
        state['execution_path'].append('classify')
        return state
    
    async def route_to_tool_node(self, state: AgentState) -> AgentState:
        """Route to appropriate tool based on classified intent"""
        intent = state.get("parsed_intent", "log_interaction")
        
        tool_mapping = {
            'general': 'general',
            'log_interaction': 'log_interaction',
            'edit_interaction': 'edit_interaction',
            'dashboard': 'dashboard_summary',
            'search': 'search_interactions',
            'followup': 'followup_generator'
        }
        
        active_tool = tool_mapping.get(intent, 'log_interaction')
        print(f"\n[AGENT] === STEP 2: Routing to Tool Node ===")
        print(f"[AGENT] Intent '{intent}' maps to Tool: '{active_tool}'")
        state['active_tool'] = active_tool
        state['execution_path'].append('route_to_tool')
        return state
    
    async def execute_tool_node(self, state: AgentState) -> AgentState:
        """Execute the chosen tool through the registry"""
        tool_name = state.get("active_tool", "log_interaction")
        print(f"\n[AGENT] === STEP 3: Executing Agent Tool -> '{tool_name}' ===")
        
        if tool_name == 'general':
            print(f"[AGENT] Skipping tool execution for general query/greeting.")
            state['final_output'] = {'status': 'success', 'output_data': {}}
            state['execution_path'].append('execute_tool')
            return state
            
        # Prepare execution payload
        notes = state.get("user_input", "")
        payload = {
            'hcp_id': 'HCP101',
            'hcp_name': 'Unknown HCP',
            'notes': notes,
            'interaction_type': 'meeting',
            'query': notes
        }
        
        # Run tool
        result = await self.tool_registry.execute_tool(tool_name, state, payload)
        print(f"[AGENT] [SUCCESS] Tool '{tool_name}' execution completed with status: {result.get('status')}")
        
        state['final_output'] = result
        state['execution_summary'] = {
            'tool': tool_name,
            'levels_executed': len(result.get('execution_path', [])),
            'status': result.get('status', 'unknown')
        }
        state['execution_path'].append('execute_tool')
        return state
    
    async def aggregate_node(self, state: AgentState) -> AgentState:
        """Aggregate results and prepare structured outputs"""
        state['execution_path'].append('aggregate')
        return state
    
    async def response_node(self, state: AgentState) -> AgentState:
        """Compile user-facing response from active tool output"""
        output = state.get("final_output", {})
        tool_name = state.get("active_tool", "")
        
        reply = ""
        if output.get("status") == "success":
            if tool_name == 'general':
                reply = "Hello! I'm your AI assistant for logging HCP interactions. How can I help you today? You can describe your interaction in natural language (e.g. 'Met Dr. Smith, discussed Prodo-X efficacy, positive sentiment, shared brochure'), and I'll fill out the form for you."
            elif tool_name == 'log_interaction':
                data = output.get("output_data", {})
                summary = data.get("summary", "")
                insights = "\n".join([f"- {i}" for i in data.get("key_insights", [])])
                reply = f"✅ **Interaction Logged Successfully!** (ID: {output.get('interaction_id')})\n\n**Summary:**\n{summary}\n\n**Key Insights:**\n{insights}"
            elif tool_name == 'edit_interaction':
                data = output.get("output_data", {})
                raw_time = data.get('updated_at', '')
                try:
                    # Strip Z or fractional seconds if needed to parse correctly
                    clean_time = raw_time.split('.')[0] if '.' in raw_time else raw_time
                    dt = datetime.fromisoformat(clean_time)
                    formatted_time = dt.strftime("%B %d, %Y at %I:%M %p")
                except Exception:
                    formatted_time = raw_time
                reply = f"✏️ **Interaction Updated Successfully!**\nUpdated At: {formatted_time}"
            elif tool_name == 'dashboard_summary':
                data = output.get("output_data", {})
                reply = data.get("report", "")
                if not reply:
                    insights = "\n".join([f"- {i}" for i in data.get("insights", [])])
                    reply = f"📊 **CRM Dashboard Summary**\n\n**Summary:**\nTotal HCP interactions logged in CRM database: {data.get('total_interactions', 0)} with an average sentiment score of {data.get('avg_sentiment', 0.0)} ({data.get('trend', 'Stable')} Trend).\n\n**Key Insights:**\n{insights}"
            elif tool_name == 'search_interactions':
                data = output.get("output_data", {})
                reply = data.get("search_matches", "No matching search results found.")
            elif tool_name == 'followup_generator':
                data = output.get("output_data", {})
                tasks = "\n".join([f"- {t}" for t in data.get("tasks", [])])
                reply = f"📅 **AI Follow-up Action Plan**\n\n- **Priority**: {str(data.get('priority', 'Medium')).upper()}\n- **Estimated Timeline**: {data.get('timeline', '14 days')}\n- **Assignee**: {data.get('assignee', 'Primary Rep')}\n\n**Action Items Tasks:**\n{tasks}"
                if data.get('updated_interaction_id'):
                    reply += f"\n\n🔄 **Success**: These tasks have been automatically added to the existing meeting log card for this HCP (Interaction ID: {data.get('updated_interaction_id')})!"
            else:
                reply = f"Processed request using {tool_name} successfully."
        else:
            reply = f"❌ Encountered an issue executing request: {output.get('error', 'Unknown error')}"
            
        print(f"\n[AGENT] === STEP 4: Compiled Response ===\n{reply}\n")
        state['messages'] = [{"role": "assistant", "content": reply}]
        state['execution_path'].append('response')
        return state

    async def run(self, input_message: str) -> Dict[str, Any]:
        """Process user input through the workflow and return final response"""
        start_time = time.time()
        
        initial_state = {
            'messages': [{"role": "user", "content": input_message}],
            'user_input': input_message,
            'parsed_intent': '',
            'active_tool': '',
            'active_node_level': ToolLevel.LEVEL_1,
            'tool_hierarchy': {},
            'tool_states': {},
            'execution_path': [],
            'current_depth': 0,
            'max_depth': 5,
            'interaction_data': {},
            'final_output': {},
            'execution_summary': {}
        }
        
        final_state = await self.agent.ainvoke(initial_state)
        
        # Safely extract message content
        last_msg = final_state['messages'][-1]
        if hasattr(last_msg, 'content'):
            reply_text = last_msg.content
        elif isinstance(last_msg, dict):
            reply_text = last_msg.get('content', '')
        else:
            reply_text = str(last_msg)

        # Prepare structured response matching backend endpoint format
        return {
            'reply': reply_text,
            'interaction': final_state['final_output'].get('output_data'),
            'execution_summary': final_state['execution_summary'],
            'processing_time': time.time() - start_time
        }
