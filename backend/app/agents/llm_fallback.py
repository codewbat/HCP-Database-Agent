import logging
from langchain_groq import ChatGroq

logger = logging.getLogger("fallback_llm")

class FallbackChatGroq:
    """
    A wrapper around ChatGroq that automatically falls back to alternative models 
    if the primary model encounters a rate limit or API error.
    """
    def __init__(self, api_key: str, temperature: float = 0.3):
        self.api_key = api_key
        self.temperature = temperature
        # List of models to try in order of preference
        self.models = [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "llama3-8b-8192",
            "mixtral-8x7b-32768"
        ]
        
    def invoke(self, *args, **kwargs):
        last_error = None
        for model in self.models:
            try:
                llm = ChatGroq(
                    model=model,
                    temperature=self.temperature,
                    groq_api_key=self.api_key
                )
                # Try executing the model call
                return llm.invoke(*args, **kwargs)
            except Exception as e:
                logger.warning(f"Model {model} failed or encountered rate limit: {e}. Attempting fallback...")
                last_error = e
                continue
        
        # If all models fail, raise the last exception
        if last_error:
            raise last_error
