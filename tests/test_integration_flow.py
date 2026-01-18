import pytest
import json
from unittest.mock import MagicMock, patch
from langchain_core.messages import AIMessage
from src.core.planner import execute_cycle
from src.core.config import WORKSPACE_DIR

@patch("src.core.planner.get_llm")
def test_planner_tool_execution(mock_get_llm):
    # 1. Setup Mock LLM Response
    # This JSON simulates a decision to write a file
    decision_json = {
        "thought": "I need to write a test file to verify the system.",
        "decision": "execute_tool",
        "action": {
            "tool": "write_file",
            "args": {
                "path": "integration_test.txt",
                "content": "System Integration Test Successful"
            }
        }
    }
    
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = AIMessage(content=f"```json\n{json.dumps(decision_json)}\n```")
    mock_get_llm.return_value = mock_llm
    
    # 2. Execute Cycle (Synchronously)
    # We call the function directly, bypassing Celery's delay() for testing
    result = execute_cycle(source="test_runner", payload={"test": "true"})
    
    # 3. Verify Results
    assert result["status"] == "success"
    assert result["decision"]["decision"] == "execute_tool"
    
    # Check if file was actually created
    test_file = WORKSPACE_DIR / "integration_test.txt"
    assert test_file.exists()
    assert test_file.read_text(encoding='utf-8') == "System Integration Test Successful"
    
    # Cleanup
    if test_file.exists():
        test_file.unlink()

@patch("src.core.planner.get_llm")
def test_planner_no_action(mock_get_llm):
    # 1. Setup Mock LLM Response (Idle)
    decision_json = {
        "thought": "Everything looks good, no action needed.",
        "decision": "wait",
        "action": None
    }
    
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = AIMessage(content=json.dumps(decision_json))
    mock_get_llm.return_value = mock_llm
    
    # 2. Execute Cycle
    result = execute_cycle(source="test_runner", payload={})
    
    # 3. Verify
    assert result["status"] == "success"
    assert result["decision"]["decision"] == "wait"
    assert result["result"] is None

@patch("src.core.planner.get_llm")
def test_planner_invalid_json_handling(mock_get_llm):
    # 1. Setup Malformed Response
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = AIMessage(content="Not a JSON string")
    mock_get_llm.return_value = mock_llm
    
    # 2. Execute Cycle
    result = execute_cycle(source="test_runner", payload={})
    
    # 3. Verify Error Handling
    # Depending on implementation, it might return status error or crash
    # The current planner catches exceptions
    assert result["status"] == "error"
    assert "JSONDecodeError" in str(result["error"]) or "Expecting value" in str(result["error"])
