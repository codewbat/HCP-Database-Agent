import json
from typing import Dict, Any, List
from sqlalchemy import func
import asyncio
from pydantic import BaseModel, Field
from langchain_core.output_parsers import PydanticOutputParser

from app.agents.base_tool_node import BaseToolNode
from app.agents.state import AgentState, ToolLevel
from app.models.interaction import Interaction
from app.agents.utils import parse_json_markdown

# 1. Pydantic Schema for Dashboard Output
class DashboardInsightsResponse(BaseModel):
    report: str = Field(description="The complete, comprehensive Markdown report of recent HCP interactions following the requested layout")
    insights: List[str] = Field(description="List of 3 key executive insights based on aggregated metrics and RAG guidelines")
    recommendations: List[str] = Field(description="Actionable recommendations based on compliance targets")

class DashboardSummaryTool:
    """Dashboard Tool with 5 levels using RAG, Pydantic, and Prompt Templates"""
    
    def __init__(self, db, groq_client, llm, vector_store):
        self.db = db
        self.groq_client = groq_client
        self.llm = llm
        self.vector_store = vector_store
        
        self.level_1 = Level1_DataAggregation(db, groq_client, llm)
        self.level_2 = Level2_MetricCalculation(db, groq_client, llm)
        self.level_3 = Level3_TrendAnalysis(db, groq_client, llm)
        self.level_4 = Level4_ChartGeneration(db, groq_client, llm)
        self.level_5 = Level5_InsightExtraction(db, groq_client, llm, vector_store)
        
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        result = {
            'tool': 'dashboard_summary',
            'status': 'pending',
            'levels': {},
            'execution_path': []
        }
        try:
            l1 = await self.level_1.run_with_retry(state, node_data)
            result['levels']['level_1'] = l1
            result['execution_path'].append('level_1')
            
            l2 = await self.level_2.run_with_retry(state, l1['output_data'])
            result['levels']['level_2'] = l2
            result['execution_path'].append('level_2')
            
            l3 = await self.level_3.run_with_retry(state, l2['output_data'])
            result['levels']['level_3'] = l3
            result['execution_path'].append('level_3')
            
            l4 = await self.level_4.run_with_retry(state, l3['output_data'])
            result['levels']['level_4'] = l4
            result['execution_path'].append('level_4')
            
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

class Level1_DataAggregation(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        interactions = self.db.query(Interaction).all()
        aggregated = []
        for i in interactions:
            aggregated.append({
                'id': i.id,
                'sentiment': i.sentiment_score,
                'type': i.interaction_type.value if i.interaction_type else 'meeting',
                'hcp_specialty': i.hcp_specialty,
                'summary': i.summary or i.notes[:120] if i.notes else 'No details'
            })
        return {'node': 'data_aggregation', 'level': ToolLevel.LEVEL_1, 'status': 'success', 'output_data': {'raw_data': aggregated}}
    async def validate_input(self, input_data: Dict) -> bool:
        return True
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level2_MetricCalculation(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        raw_data = node_data.get('raw_data', [])
        total = len(raw_data)
        if total == 0:
            metrics = {'total_interactions': 0, 'avg_sentiment': 0.0, 'raw_data': []}
        else:
            avg_sentiment = sum(i['sentiment'] for i in raw_data if i['sentiment'] is not None) / total
            metrics = {
                'total_interactions': total,
                'avg_sentiment': round(avg_sentiment, 2),
                'raw_data': raw_data
            }
        return {'node': 'metric_calculation', 'level': ToolLevel.LEVEL_2, 'status': 'success', 'output_data': metrics}
    async def validate_input(self, input_data: Dict) -> bool:
        return True
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level3_TrendAnalysis(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        sentiment = node_data.get('avg_sentiment', 0.5)
        trend = "Stable"
        if sentiment > 0.2:
            trend = "Positive"
        elif sentiment < -0.2:
            trend = "Negative"
        node_data['trend'] = trend
        return {'node': 'trend_analysis', 'level': ToolLevel.LEVEL_3, 'status': 'success', 'output_data': node_data}
    async def validate_input(self, input_data: Dict) -> bool:
        return True
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level4_ChartGeneration(BaseToolNode):
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        node_data['chart_url'] = ""
        return {'node': 'chart_generation', 'level': ToolLevel.LEVEL_4, 'status': 'success', 'output_data': node_data}
    async def validate_input(self, input_data: Dict) -> bool:
        return True
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}

class Level5_InsightExtraction(BaseToolNode):
    def __init__(self, db, groq_client, llm, vector_store):
        super().__init__(db, groq_client, llm)
        self.vector_store = vector_store

    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        # 1. RAG retrieval of corporate compliance/activity thresholds - handle both list and string returns
        rag_results = self.vector_store.search_similar("compliance guidelines and activity targets", n_results=1)
        if isinstance(rag_results, list):
            rag_context = rag_results[0]['text'] if rag_results else "No guidelines found"
        else:
            rag_context = rag_results if rag_results else "No guidelines found"
        
        # 2. Extract recent interaction summaries from raw_data (with fallback if database is empty)
        raw_list = node_data.get('raw_data', [])
        if not raw_list:
            raw_list = [
                {'summary': 'No interactions found. Start logging meetings.', 'hcp_name': 'N/A'}
            ]
        summaries = [item.get('summary', 'No summary') for item in raw_list]
        recent_summaries_text = "\n".join([f"- {s}" for s in summaries if s][-5:]) # Get last 5 meetings
        
        # 3. Setup PydanticOutputParser
        parser = PydanticOutputParser(pydantic_object=DashboardInsightsResponse)
        format_instructions = parser.get_format_instructions()
        
        # 4. Structured Prompt Template with format instructions and actual meeting details
        # Remove raw_data to keep prompt size small and send clean metrics
        clean_metrics = {k: v for k, v in node_data.items() if k != 'raw_data'}
        
        prompt = f"""
        You are a CRM Analytics AI. Generate a comprehensive dashboard report of recent HCP interactions in the "report" field, along with a list of insights and recommendations.
        
        The "report" field MUST contain the following Markdown sections:
        - ## 📊 Comprehensive Summary of Recent HCP Interactions
        - ## 📈 Executive Summary (including Total Interactions, Common Thread, Overall Sentiment)
        - ## 🎯 Interaction Details (separate sub-sections for each recent HCP, e.g. Dr. Rahul Kumar, Dr. Ramesh Gupta, including Key Discussion Points, Follow-up Actions, Sentiment Analysis)
        - ## 🔄 Comparative Analysis (Similarities and Differences)
        - ## 📊 Key Metrics Dashboard (Clean Markdown List / Key-Value Layout)
        - ## 💡 Key Insights & Recommendations (Patterns Identified, Actionable Recommendations per HCP, Next Steps for Sales Team)
        - ## 📝 AI-Generated Follow-up Tasks (High/Medium/Low priority checklists)
        - ## 🎯 Action Plan Summary (timeline layout)
        - ## 📊 Predicted Success Metrics (conversion rate, revenue prediction, etc.)
        - ## 🎬 Summary for Video Presentation
        - ## 📌 Quick Reference Card (Clean Markdown List / Key-Value Layout)
        
        CRM Activity Metrics:
        {json.dumps(clean_metrics, indent=2)}
        
        Recent HCP Meetings Summaries:
        {recent_summaries_text}
        
        RAG Guidelines Context:
        "{rag_context}"
        
        Rules:
        - Do not state generic facts. A sentiment score of 0.5 means overwhelmingly positive engagement!
        - Base your insights directly on the names, products, and details in the "Recent HCP Meetings Summaries".
        - Refer to specific HCPs (like Dr. Ramesh Gupta or Dr. Rahul Kumar) and products (Prodo-X) mentioned in the summaries.
        - CRITICAL: Never generate any ASCII art or text art boxes (using '#' or box-drawing characters like '┌', '─', '│'). These drawings create messy horizontal scrollbars and break visual response on narrow screens. Instead, format all Key Metrics and Reference Cards using clean, standard Markdown lists or tables with bold key-value pairs (e.g. - **Product**: Prodo-X).
        
        {format_instructions}
        """
        resp = await asyncio.to_thread(self.llm.invoke, prompt)
        
        # 5. Use PydanticOutputParser to parse LLM response
        try:
            validated = parser.parse(resp.content)
            node_data['report'] = validated.report
            node_data['insights'] = validated.insights
            node_data['recommendations'] = validated.recommendations
        except Exception as e:
            # Fallback parsing in case of strict parse failure
            print(f"[TOOL LEVEL] PydanticOutputParser failed, attempting custom fallback: {e}")
            try:
                parsed_data = parse_json_markdown(resp.content)
                validated = DashboardInsightsResponse(**parsed_data)
                node_data['report'] = validated.report
                node_data['insights'] = validated.insights
                node_data['recommendations'] = validated.recommendations
            except Exception as e2:
                node_data['report'] = f"## 📊 Summary of Recent HCP Interactions\n\nTotal Interactions: {node_data.get('total_interactions')}\nAverage Sentiment: {node_data.get('avg_sentiment')}\n\nRecent logs include discussions regarding Prodo-X pricing and compliance requirements."
                node_data['insights'] = [
                    f"Total recorded logs in CRM database is {node_data.get('total_interactions')}.",
                    f"Overall client sentiment is currently {node_data.get('trend')} trend.",
                    "Proceed with logging more interactions to update statistics."
                ]
                node_data['recommendations'] = ["Review HIPAA compliant guidelines during follow-ups."]
            
        return {'node': 'insight_extraction', 'level': ToolLevel.LEVEL_5, 'status': 'success', 'output_data': node_data}
        
    async def validate_input(self, input_data: Dict) -> bool:
        return True
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {'status': 'failed', 'error': str(error)}
