import os
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.language_models.chat_models import BaseChatModel
from google.api_core.client_options import ClientOptions

def get_llm(model_type: str = "fast") -> BaseChatModel:
    """
    Returns the configured LLM instance.
    Args:
        model_type: "fast" (default) or "complex"
    """
    # 1. Determine Model Name
    if model_type == "complex":
        model = os.getenv("COMPLEX_MODEL", "gemini-3-pro-preview")
    else:
        model = os.getenv("FAST_MODEL", os.getenv("LLM_MODEL", "gemini-3-flash-preview"))
    
    # 2. Check if it's a Gemini model
    if model.lower().startswith("gemini"):
        api_key = os.getenv("GEMINI_API_KEY")
        base_url = os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")
        
        # Extract API Endpoint from base_url for ClientOptions
        # Example: https://api.evolink.ai/v1beta -> api.evolink.ai
        # api_endpoint = base_url.replace("https://", "").replace("http://", "").split("/")[0]
        
        # Try passing full base url or host with protocol?
        # If httpx complains about missing protocol, maybe we need to keep it.
        # But google-genai usually expects just the host. 
        # Let's try to pass the base_url but stripping the version if needed, 
        # or just the host if we can configure transport to use https.
        
        # Actually, let's try passing the full URL prefix without version
        if "https://" in base_url:
            protocol = "https://"
            host = base_url.replace("https://", "").split("/")[0]
        else:
            protocol = "http://"
            host = base_url.replace("http://", "").split("/")[0]
            
        # api_endpoint = f"{protocol}{host}" 
        # Try just the host first, maybe the issue is how it's passed.
        # The previous error was "Request URL is missing...".
        # If I pass "api.evolink.ai", httpx gets "api.evolink.ai/..." which is invalid.
        # So I MUST pass "https://api.evolink.ai" if the SDK doesn't prepend it.
        
        api_endpoint = f"{protocol}{host}" # e.g. https://api.evolink.ai

        if not api_key:
            print("Warning: GEMINI_API_KEY not found.")

        # Using Native Google Client
        return ChatGoogleGenerativeAI(
            model=model,
            google_api_key=api_key,
            temperature=0.7,
            client_options={"api_endpoint": api_endpoint},
        )
    else:
        # Fallback to OpenAI Client
        api_key = os.getenv("OPENAI_API_KEY")
        base_url = os.getenv("OPENAI_API_BASE")
        
        if not api_key:
            print("Warning: OPENAI_API_KEY not found.")
            
        return ChatOpenAI(
            api_key=api_key, # type: ignore
            base_url=base_url,
            model=model,
            temperature=0.7
        )
