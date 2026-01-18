import os
from langchain_openai import ChatOpenAI
from langchain_core.language_models.chat_models import BaseChatModel

def get_llm() -> BaseChatModel:
    """
    Returns the configured LLM instance.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("OPENAI_API_BASE")
    model = os.getenv("LLM_MODEL", "gpt-5.2")
    
    if not api_key:
        # Fallback for testing/init without keys
        # In a real scenario, this might raise an error or return a mock
        print("Warning: OPENAI_API_KEY not found. Using mock/fake LLM if available or failing.")
        
    return ChatOpenAI(
        api_key=api_key, # type: ignore
        base_url=base_url,
        model=model,
        temperature=0.7
    )
