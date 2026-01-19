import os
import sys
from pathlib import Path
from langchain_core.messages import HumanMessage

# Add src to path
sys.path.append(str(Path(__file__).parent.parent))

from src.utils.maas import get_llm
from dotenv import load_dotenv

def test_api_connectivity():
    # Load env vars
    env_path = Path(__file__).parent.parent / ".env"
    load_dotenv(env_path)
    
    print(f"Loading env from {env_path}")
    print(f"API Base: {os.getenv('OPENAI_API_BASE')}")
    # Mask key for security in logs
    key = os.getenv('OPENAI_API_KEY')
    print(f"API Key: {key[:5]}...{key[-4:] if key else 'None'}")

    models_to_test = ["fast", "complex"]
    
    for m_type in models_to_test:
        print(f"\n{'='*20} Testing {m_type.upper()} Model {'='*20}")
        try:
            llm = get_llm(m_type)
            print(f"Model Name: {llm.model_name}")
            
            print("Sending request: 'Hello, who are you?'...")
            response = llm.invoke([HumanMessage(content="Hello, who are you? Please answer in one short sentence.")])
            
            print(f"Response: {response.content}")
            print(f"✅ {m_type.upper()} Model Test PASSED")
            
        except Exception as e:
            print(f"❌ {m_type.upper()} Model Test FAILED")
            print(f"Error: {str(e)}")

if __name__ == "__main__":
    test_api_connectivity()
