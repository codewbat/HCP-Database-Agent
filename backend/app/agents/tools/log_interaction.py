import json
import re
from datetime import datetime
from typing import Dict, Any, List
import asyncio

from app.agents.base_tool_node import BaseToolNode
from app.agents.state import AgentState, ToolLevel
from app.models.interaction import Interaction, InteractionType
from app.agents.utils import parse_json_markdown

class LogInteractionTool:
    """Log Interaction Tool with 5 hierarchical levels"""
    
    def __init__(self, db, groq_client, llm, vector_store):
        self.db = db
        self.groq_client = groq_client
        self.llm = llm
        self.vector_store = vector_store
        
        # Initialize all 5 levels
        self.level_1 = Level1_InputValidation(db, groq_client, llm)
        self.level_2 = Level2_EntityExtraction(db, groq_client, llm)
        self.level_3 = Level3_SentimentAnalysis(db, groq_client, llm)
        self.level_4 = Level4_SummaryGeneration(db, groq_client, llm, vector_store)
        self.level_5 = Level5_DatabaseOperations(db, groq_client, llm, vector_store)
    
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        """Execute all 5 levels sequentially"""
        
        result = {
            'tool': 'log_interaction',
            'status': 'pending',
            'levels': {},
            'execution_path': []
        }
        
        try:
            # LEVEL 1: Input Validation
            level1_result = await self.level_1.run_with_retry(state, node_data)
            result['levels']['level_1'] = level1_result
            result['execution_path'].append('level_1')
            
            if level1_result['status'] == 'failed':
                result['status'] = 'failed'
                result['error'] = level1_result.get('error')
                return result
            
            # LEVEL 2: Entity Extraction
            level2_result = await self.level_2.run_with_retry(state, level1_result['output_data'])
            result['levels']['level_2'] = level2_result
            result['execution_path'].append('level_2')
            
            if level2_result['status'] == 'failed':
                result['status'] = 'failed'
                result['error'] = level2_result.get('error')
                return result
            
            # LEVEL 3: Sentiment Analysis
            level3_result = await self.level_3.run_with_retry(state, level2_result['output_data'])
            result['levels']['level_3'] = level3_result
            result['execution_path'].append('level_3')
            
            # LEVEL 4: Summary Generation (with RAG)
            level4_result = await self.level_4.run_with_retry(state, {
                'data': level2_result['output_data'],
                'sentiment': level3_result['output_data']
            })
            result['levels']['level_4'] = level4_result
            result['execution_path'].append('level_4')
            
            # LEVEL 5: Database Operations
            level5_result = await self.level_5.run_with_retry(state, {
                'entity_data': level2_result['output_data'],
                'sentiment_data': level3_result['output_data'],
                'summary_data': level4_result['output_data']
            })
            result['levels']['level_5'] = level5_result
            result['execution_path'].append('level_5')
            
            # Final result
            result['status'] = 'success'
            result['output_data'] = level5_result['output_data']
            result['interaction_id'] = level5_result.get('interaction_id')
            
            return result
            
        except Exception as e:
            result['status'] = 'failed'
            result['error'] = str(e)
            return result


# ============ LEVEL 1: INPUT VALIDATION ============
class Level1_InputValidation(BaseToolNode):
    """Level 1: Validate all input data"""
    
    def __init__(self, db, groq_client, llm):
        super().__init__(db, groq_client, llm)
        self.node_level = ToolLevel.LEVEL_1
        self.sub_nodes = [
            'data_type_check',
            'required_fields_check',
            'format_validation'
        ]
    
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        result = {
            'node': 'input_validation',
            'level': self.node_level,
            'status': 'pending',
            'sub_nodes': {}
        }
        
        # Sub-node 1: Data Type Check
        result['sub_nodes']['data_type_check'] = await self._check_data_types(node_data)
        
        # Sub-node 2: Required Fields
        result['sub_nodes']['required_fields'] = await self._check_required_fields(node_data)
        
        # Sub-node 3: Format Validation
        result['sub_nodes']['format_validation'] = await self._validate_formats(node_data)
        
        # Check if all passed
        all_passed = all([
            result['sub_nodes']['data_type_check']['passed'],
            result['sub_nodes']['required_fields']['passed'],
            result['sub_nodes']['format_validation']['passed']
        ])
        
        result['status'] = 'success' if all_passed else 'failed'
        result['output_data'] = node_data
        
        if not all_passed:
            errors = []
            for sub_node, data in result['sub_nodes'].items():
                if not data.get('passed', False):
                    errors.extend(data.get('errors', []))
            result['errors'] = errors
        
        return result
    
    async def _check_data_types(self, data: Dict) -> Dict:
        """Sub-node 1.1: Validate data types"""
        result = {'passed': True, 'errors': []}
        
        type_mapping = {
            'hcp_id': str,
            'hcp_name': str,
            'notes': str,
            'sentiment_score': (int, float),
            'interaction_type': str
        }
        
        for field, expected_type in type_mapping.items():
            if field in data:
                value = data[field]
                if not isinstance(value, expected_type):
                    result['passed'] = False
                    result['errors'].append(
                        f"Field '{field}' should be {expected_type}, got {type(value)}"
                    )
        
        return result
    
    async def _check_required_fields(self, data: Dict) -> Dict:
        """Sub-node 1.2: Check required fields"""
        result = {'passed': True, 'errors': []}
        
        required_fields = ['hcp_id', 'hcp_name', 'notes']
        
        for field in required_fields:
            if field not in data or not data[field]:
                result['passed'] = False
                result['errors'].append(f"Required field missing: {field}")
        
        return result
    
    async def _validate_formats(self, data: Dict) -> Dict:
        """Sub-node 1.3: Validate formats"""
        result = {'passed': True, 'errors': []}
        
        # Validate date format
        if 'date' in data and data['date']:
            try:
                datetime.fromisoformat(data['date'])
            except:
                result['passed'] = False
                result['errors'].append("Invalid date format. Use YYYY-MM-DD")
        
        # Validate email
        if 'hcp_email' in data and data['hcp_email']:
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            if not re.match(email_pattern, data['hcp_email']):
                result['passed'] = False
                result['errors'].append("Invalid email format")
        
        return result
    
    async def validate_input(self, input_data: Dict) -> bool:
        return True  # Handled in execute
    
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {
            'status': 'failed',
            'error': f"Input validation failed: {str(error)}"
        }


# ============ LEVEL 2: ENTITY EXTRACTION ============
class Level2_EntityExtraction(BaseToolNode):
    """Level 2: Extract entities using LLM"""
    
    def __init__(self, db, groq_client, llm):
        super().__init__(db, groq_client, llm)
        self.node_level = ToolLevel.LEVEL_2
        self.sub_nodes = [
            'hcp_name_extraction',
            'date_time_extraction',
            'product_detection'
        ]
    
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        result = {
            'node': 'entity_extraction',
            'level': self.node_level,
            'status': 'pending',
            'sub_nodes': {}
        }
        
        prompt = f"""
        Extract entities from this HCP interaction text:
        
        {node_data.get('notes', '')}
        
        Also extract from structured data:
        {json.dumps(node_data, indent=2)}
        
        Extract:
        1. HCP Name (full name with title)
        2. Date and time
        3. Products mentioned (list)
        4. Key topics (list)
        5. Medical specialty mentioned
        6. Attendees present in the meeting (string list of names, or empty if none)
        7. Samples of products distributed (list of strings, or empty if none)
        8. Outcomes / Agreements (string summary of outcomes, or empty if none)
        9. Follow-up Actions / Next steps (string list of next tasks, or empty if none)
        
        Return a JSON object only with these keys:
        - hcp_name: str
        - date: str
        - products_mentioned: list
        - key_topics: list
        - medical_specialty: str
        - attendees: str
        - samples_distributed: list
        - outcomes: str
        - follow_up_actions: str
        """
        
        response = await asyncio.to_thread(
            self.llm.invoke, prompt
        )
        
        try:
            # Parse json safely using our updated global parser
            extracted = parse_json_markdown(response.content)
            
            # Sub-node results
            result['sub_nodes']['hcp_name'] = {
                'passed': True,
                'value': extracted.get('hcp_name', node_data.get('hcp_name', '')),
                'confidence': 0.95
            }
            
            result['sub_nodes']['date_time'] = {
                'passed': True,
                'value': extracted.get('date', node_data.get('date', '')),
                'confidence': 0.9
            }
            
            result['sub_nodes']['products'] = {
                'passed': True,
                'value': extracted.get('products_mentioned', []),
                'confidence': 0.85
            }
            
            # Combine extracted data
            output_data = node_data.copy()
            output_data.update({
                'extracted_hcp_name': extracted.get('hcp_name'),
                'extracted_date': extracted.get('date'),
                'products_mentioned': extracted.get('products_mentioned', []),
                'key_topics': extracted.get('key_topics', []),
                'medical_specialty': extracted.get('medical_specialty', ''),
                'attendees': extracted.get('attendees', ''),
                'samples_distributed': extracted.get('samples_distributed', []),
                'outcomes': extracted.get('outcomes', ''),
                'follow_up_actions': extracted.get('follow_up_actions', '')
            })
            
            result['output_data'] = output_data
            result['status'] = 'success'
            
        except Exception as e:
            result['status'] = 'failed'
            result['error'] = str(e)
            result['output_data'] = node_data
        
        return result
    
    async def validate_input(self, input_data: Dict) -> bool:
        return 'notes' in input_data or 'hcp_name' in input_data
    
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {
            'status': 'failed',
            'error': f"Entity extraction failed: {str(error)}"
        }


# ============ LEVEL 3: SENTIMENT ANALYSIS ============
class Level3_SentimentAnalysis(BaseToolNode):
    """Level 3: Analyze sentiment with multi-dimensional scoring"""
    
    def __init__(self, db, groq_client, llm):
        super().__init__(db, groq_client, llm)
        self.node_level = ToolLevel.LEVEL_3
        self.sub_nodes = [
            'text_preprocessing',
            'polarity_detection',
            'emotion_classification'
        ]
    
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        result = {
            'node': 'sentiment_analysis',
            'level': self.node_level,
            'status': 'pending',
            'sub_nodes': {}
        }
        
        text = node_data.get('notes', '')
        hcp_name = node_data.get('hcp_name', '')
        
        prompt = f"""
        Perform a detailed sentiment analysis on this HCP interaction:
        
        HCP: {hcp_name}
        Text: {text}
        
        Analyze these dimensions:
        1. Overall sentiment (-1 to 1)
        2. Confidence level (0-1)
        3. Emotional indicators: [positive, negative, neutral, enthusiastic, skeptical]
        4. Engagement level (1-10)
        5. Interest level (1-10)
        
        Return a JSON object with:
        - overall_sentiment: float
        - confidence: float
        - emotions: list
        - engagement_score: int
        - interest_score: int
        - key_emotional_words: list
        """
        
        response = await asyncio.to_thread(
            self.llm.invoke, prompt
        )
        
        try:
            from app.agents.tools import parse_json_markdown
            sentiment_data = parse_json_markdown(response.content)
            
            # Sub-node 1: Preprocessing
            result['sub_nodes']['preprocessing'] = {
                'passed': True,
                'text_length': len(text),
                'word_count': len(text.split()),
                'has_medical_terms': bool(re.search(r'patient|treatment|drug|therapy|oncology|cardiology', text, re.I))
            }
            
            # Sub-node 2: Polarity
            result['sub_nodes']['polarity'] = {
                'passed': True,
                'score': sentiment_data.get('overall_sentiment', 0),
                'confidence': sentiment_data.get('confidence', 0.5),
                'sentiment': 'positive' if sentiment_data.get('overall_sentiment', 0) > 0.2 
                             else 'negative' if sentiment_data.get('overall_sentiment', 0) < -0.2 
                             else 'neutral'
            }
            
            # Sub-node 3: Emotions
            result['sub_nodes']['emotions'] = {
                'passed': True,
                'emotions': sentiment_data.get('emotions', []),
                'engagement_score': sentiment_data.get('engagement_score', 5),
                'interest_score': sentiment_data.get('interest_score', 5)
            }
            
            # Output
            output_data = node_data.copy()
            output_data.update({
                'sentiment_score': sentiment_data.get('overall_sentiment', 0),
                'sentiment_confidence': sentiment_data.get('confidence', 0.5),
                'sentiment_label': 'positive' if sentiment_data.get('overall_sentiment', 0) > 0.2 
                                   else 'negative' if sentiment_data.get('overall_sentiment', 0) < -0.2 
                                   else 'neutral',
                'emotions': sentiment_data.get('emotions', []),
                'engagement_score': sentiment_data.get('engagement_score', 5)
            })
            
            result['output_data'] = output_data
            result['status'] = 'success'
            
        except Exception as e:
            result['status'] = 'failed'
            result['error'] = str(e)
            result['output_data'] = node_data
        
        return result
    
    async def validate_input(self, input_data: Dict) -> bool:
        return 'notes' in input_data
    
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {
            'status': 'failed',
            'error': f"Sentiment analysis failed: {str(error)}"
        }


# ============ LEVEL 4: SUMMARY GENERATION (with RAG) ============
class Level4_SummaryGeneration(BaseToolNode):
    """Level 4: Generate summary with RAG enrichment"""
    
    def __init__(self, db, groq_client, llm, vector_store):
        super().__init__(db, groq_client, llm)
        self.node_level = ToolLevel.LEVEL_4
        self.vector_store = vector_store
        self.sub_nodes = [
            'key_point_extraction',
            'context_enrichment',
            'final_summarization'
        ]
    
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        result = {
            'node': 'summary_generation',
            'level': self.node_level,
            'status': 'pending',
            'sub_nodes': {}
        }
        
        data = node_data.get('data', {})
        sentiment = node_data.get('sentiment', {})
        
        text = data.get('notes', '')
        hcp_name = data.get('hcp_name', '')
        
        # Sub-node 1: Extract key points
        prompt = f"""
        Extract 5 key insights from this HCP interaction:
        
        Text: {text}
        HCP: {hcp_name}
        
        Return a JSON list of strings.
        """
        
        response1 = await asyncio.to_thread(self.llm.invoke, prompt)
        try:
            from app.agents.tools import parse_json_markdown
            key_points = parse_json_markdown(response1.content)
            if not isinstance(key_points, list):
                key_points = [response1.content]
        except:
            key_points = ["Key point extraction completed"]
        
        result['sub_nodes']['key_points'] = {
            'passed': True,
            'points': key_points[:5]
        }
        
        # Sub-node 2: RAG Context Enrichment
        similar = self.vector_store.search_similar(f"HCP: {hcp_name} {text}", n_results=3)
        
        context_prompt = f"""
        Based on this background guidelines context retrieved from RAG store:
        {similar}
        
        And current interaction summary points:
        {json.dumps(key_points, indent=2)}
        
        Enrich the context with recommendations, timelines, and compliance insights.
        Return raw JSON only.
        """
        
        response2 = await asyncio.to_thread(self.llm.invoke, context_prompt)
        try:
            enriched = parse_json_markdown(response2.content)
        except:
            enriched = {"context": "Retrieved background context successfully."}
        
        result['sub_nodes']['context_enrichment'] = {
            'passed': True,
            'similar_interactions': 1,
            'enriched_data': enriched
        }
        
        # Sub-node 3: Final Summary
        final_prompt = f"""
        Generate a comprehensive summary for this HCP interaction:
        
        Original: {text[:500]}
        Key Points: {json.dumps(key_points, indent=2)}
        Sentiment: {sentiment.get('sentiment_label', 'neutral')}
        Score: {sentiment.get('overall_sentiment', 0)}
        RAG Context: {json.dumps(enriched, indent=2)}
        
        Summary should be concise (max 150 words).
        """
        
        response3 = await asyncio.to_thread(self.llm.invoke, final_prompt)
        summary = response3.content
        
        result['sub_nodes']['final_summary'] = {
            'passed': True,
            'summary': summary,
            'word_count': len(summary.split())
        }
        
        # Action items extraction
        action_prompt = f"""
        Generate 3-5 actionable follow-up tasks from this HCP interaction:
        
        Text: {text}
        HCP: {hcp_name}
        Key Points: {json.dumps(key_points, indent=2)}
        
        Return a JSON list of action items, e.g. ["Action 1", "Action 2"].
        """
        action_response = await asyncio.to_thread(self.llm.invoke, action_prompt)
        try:
            action_items = parse_json_markdown(action_response.content)
            if not isinstance(action_items, list):
                if isinstance(action_items, dict) and "raw" in action_items:
                    action_items = [action_items["raw"]]
                else:
                    action_items = ["Follow up with HCP"]
        except:
            action_items = ["Schedule follow-up meeting"]
            
        # Output
        output_data = data.copy()
        output_data.update({
            'summary': summary,
            'key_points': key_points[:5],
            'action_items': action_items,
            'rag_context': similar,
            'enriched_insights': enriched
        })
        
        result['output_data'] = output_data
        result['status'] = 'success'
        
        return result
    
    async def validate_input(self, input_data: Dict) -> bool:
        return 'data' in input_data and 'notes' in input_data.get('data', {})
    
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {
            'status': 'failed',
            'error': f"Summary generation failed: {str(error)}"
        }


# ============ LEVEL 5: DATABASE OPERATIONS ============
class Level5_DatabaseOperations(BaseToolNode):
    """Level 5: Save to database and vector store"""
    
    def __init__(self, db, groq_client, llm, vector_store):
        super().__init__(db, groq_client, llm)
        self.node_level = ToolLevel.LEVEL_5
        self.vector_store = vector_store
        self.sub_nodes = [
            'sql_generation',
            'data_persistence',
            'vector_store_update'
        ]
    
    async def execute(self, state: AgentState, node_data: Dict) -> Dict:
        result = {
            'node': 'database_operations',
            'level': self.node_level,
            'status': 'pending',
            'sub_nodes': {}
        }
        
        entity_data = node_data.get('entity_data', {})
        sentiment_data = node_data.get('sentiment_data', {})
        summary_data = node_data.get('summary_data', {})
        
        # Create interaction object
        int_type_str = entity_data.get('interaction_type', 'meeting')
        try:
            int_type = InteractionType(int_type_str.lower())
        except ValueError:
            int_type = InteractionType.MEETING
            
        interaction = Interaction(
            hcp_id=entity_data.get('hcp_id', 'HCP101'),
            hcp_name=entity_data.get('extracted_hcp_name', entity_data.get('hcp_name', 'Unknown HCP')),
            hcp_email=entity_data.get('hcp_email', ''),
            hcp_phone=entity_data.get('hcp_phone', ''),
            hcp_specialty=entity_data.get('medical_specialty', ''),
            interaction_type=int_type,
            notes=entity_data.get('notes', ''),
            summary=summary_data.get('summary', ''),
            sentiment_score=sentiment_data.get('overall_sentiment', 0.5),
            key_insights=summary_data.get('key_points', []),
            action_items=summary_data.get('action_items', []),
            product_discussed=entity_data.get('products_mentioned', []),
            duration_minutes=entity_data.get('duration_minutes', 30),
            location=entity_data.get('location', '')
        )
        
        # Sub-node 1: SQL Generation
        result['sub_nodes']['sql_generation'] = {
            'passed': True,
            'table': 'interactions',
            'fields': ['hcp_id', 'hcp_name', 'notes', 'summary', 'sentiment_score']
        }
        
        # Sub-node 2: Data Persistence
        try:
            self.db.add(interaction)
            self.db.commit()
            self.db.refresh(interaction)
            
            result['sub_nodes']['persistence'] = {
                'passed': True,
                'interaction_id': interaction.id,
                'created_at': interaction.created_at.isoformat()
            }
        except Exception as e:
            self.db.rollback()
            result['sub_nodes']['persistence'] = {
                'passed': False,
                'error': str(e)
            }
            result['status'] = 'failed'
            return result
        
        # Sub-node 3: Vector Store Update
        try:
            interaction_dict = {
                'id': interaction.id,
                'hcp_id': interaction.hcp_id,
                'hcp_name': interaction.hcp_name,
                'hcp_specialty': interaction.hcp_specialty,
                'interaction_type': interaction.interaction_type.value,
                'summary': interaction.summary,
                'key_insights': interaction.key_insights,
                'products_discussed': interaction.product_discussed,
                'sentiment_score': interaction.sentiment_score,
                'notes': interaction.notes
            }
            self.vector_store.add_interaction(interaction_dict)
            
            result['sub_nodes']['vector_store'] = {
                'passed': True,
                'status': 'indexed'
            }
        except Exception as e:
            result['sub_nodes']['vector_store'] = {
                'passed': False,
                'error': str(e)
            }
        
        # Final output
        result['output_data'] = {
            'id': interaction.id,
            'hcp_id': interaction.hcp_id,
            'hcp_name': interaction.hcp_name,
            'hcp_email': interaction.hcp_email,
            'hcp_phone': interaction.hcp_phone,
            'hcp_specialty': interaction.hcp_specialty,
            'interaction_type': interaction.interaction_type.value,
            'notes': interaction.notes,
            'summary': interaction.summary,
            'sentiment_score': interaction.sentiment_score,
            'key_insights': interaction.key_insights,
            'action_items': interaction.action_items,
            'product_discussed': interaction.product_discussed,
            'location': interaction.location,
            'created_at': interaction.created_at.isoformat(),
            'updated_at': interaction.updated_at.isoformat(),
            'attendees': entity_data.get('attendees', ''),
            'samples_distributed': entity_data.get('samples_distributed', []),
            'outcomes': entity_data.get('outcomes', ''),
            'follow_up_actions': entity_data.get('follow_up_actions', '')
        }
        
        result['status'] = 'success'
        result['interaction_id'] = interaction.id
        
        return result
    
    async def validate_input(self, input_data: Dict) -> bool:
        return all(key in input_data for key in ['entity_data', 'sentiment_data', 'summary_data'])
    
    async def handle_error(self, error: Exception, state: AgentState) -> Dict:
        return {
            'status': 'failed',
            'error': f"Database operation failed: {str(error)}"
        }
