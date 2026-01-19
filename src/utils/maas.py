import os
from langchain_openai import ChatOpenAI
from langchain_core.language_models.chat_models import BaseChatModel

def get_llm(model_type: str = "fast") -> BaseChatModel:
    """
    Returns the configured LLM instance.
    Args:
        model_type: "fast" (default) or "complex"
    """
    api_key = os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("OPENAI_API_BASE")
    
    if model_type == "complex":
        model = os.getenv("COMPLEX_MODEL", "gpt-5.2")
    else:
        # Default to FAST_MODEL, fallback to LLM_MODEL, fallback to gpt-5.2
        model = os.getenv("FAST_MODEL", os.getenv("LLM_MODEL", "gpt-5.2"))
    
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
