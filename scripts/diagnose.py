import os
import sys
import redis
from src.core.config import REDIS_URL
from src.utils.maas import get_llm
from langchain_core.messages import HumanMessage

def check_redis():
    print("Checking Redis connection...")
    try:
        r = redis.from_url(REDIS_URL)
        r.ping()
        print("✅ Redis connected successfully.")
        return True
    except Exception as e:
        print(f"❌ Redis connection failed: {e}")
        return False

def check_llm():
    print("Checking LLM connection...")
    try:
        llm = get_llm()
        api_key = llm.openai_api_key
        if not api_key:
            print("❌ OPENAI_API_KEY is not set!")
            return False
            
        print(f"Using API Key: {api_key[:4]}...{api_key[-4:]}")
        # Make a minimal call
        resp = llm.invoke([HumanMessage(content="Hello, reply with 'OK'.")])
        print(f"LLM Response: {resp.content}")
        print("✅ LLM connected successfully.")
        return True
    except Exception as e:
        print(f"❌ LLM connection failed: {e}")
        return False

if __name__ == "__main__":
    redis_ok = check_redis()
    llm_ok = check_llm()
    
    if redis_ok and llm_ok:
        print("\n✅ All systems GO. Ready for End-to-End test.")
        sys.exit(0)
    else:
        print("\n❌ Environment diagnosis failed.")
        sys.exit(1)
