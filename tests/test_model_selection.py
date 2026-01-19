import os
import sys
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent.parent))

from src.utils.maas import get_llm

def test_model_selection():
    # Load env vars (simulated or rely on dotenv if loaded by app)
    # Since we modified .env, we should rely on python-dotenv if used, 
    # but here we can just check what get_llm returns based on current os.environ 
    # OR we need to load .env manually if it's not loaded.
    # The app likely loads .env in config.py or main entry.
    # Let's try loading it manually to be sure.
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent.parent / ".env")
    
    print("Testing Fast Model...")
    llm_fast = get_llm("fast")
    print(f"Fast Model Name: {llm_fast.model_name}")
    assert llm_fast.model_name == "gemini-3-flash-preview", f"Expected gemini-3-flash-preview, got {llm_fast.model_name}"
    
    print("Testing Complex Model...")
    llm_complex = get_llm("complex")
    print(f"Complex Model Name: {llm_complex.model_name}")
    assert llm_complex.model_name == "gpt-5.2", f"Expected gpt-5.2, got {llm_complex.model_name}"
    
    print("ALL TESTS PASSED")

if __name__ == "__main__":
    test_model_selection()
