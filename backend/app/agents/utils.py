import json
import re
from typing import Dict, Any

def parse_json_markdown(text: str) -> Any:
    """
    Parse JSON from markdown code blocks or raw JSON strings.
    Handles both ```json ... ``` and raw JSON. Works for both objects and lists.
    """
    if not text:
        return {}
    
    # Remove markdown code blocks
    text = re.sub(r'```json\s*', '', text)
    text = re.sub(r'```\s*$', '', text)
    text = text.strip()
    
    # Try to find JSON pattern (object or list)
    json_match = re.search(r'(\{.*\}|\[.*\])', text, re.DOTALL)
    if json_match:
        text = json_match.group()
    
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Fallback: try to fix common formatting issues
        text = text.replace("“", "\"").replace("”", "\"")
        try:
            return json.loads(text)
        except Exception:
            return {"raw": text, "error": "Could not parse JSON"}

def safe_get(data: Dict, key: str, default=None):
    """Safe dictionary get with nested support (e.g. key='a.b.c')"""
    if not data:
        return default
    keys = key.split('.')
    for k in keys:
        if isinstance(data, dict):
            data = data.get(k, default)
        else:
            return default
    return data
