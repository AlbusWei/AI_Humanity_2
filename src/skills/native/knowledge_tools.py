from langchain_core.tools import tool
from src.memory.efka_indexer import indexer

@tool
def knowledge_search(query: str) -> str:
    """
    Searches the internal knowledge base (EFKA).
    """
    results = indexer.search(query)
    return str(results)
