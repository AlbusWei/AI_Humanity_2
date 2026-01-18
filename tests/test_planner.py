import pytest
from unittest.mock import patch, MagicMock
from src.core.planner import build_context

@patch("src.core.planner.state_manager")
def test_build_context(mock_state_manager):
    # Mock state
    mock_state = MagicMock()
    mock_state.json.return_value = '{"goal": "test"}'
    mock_state_manager.load_state.return_value = mock_state
    
    context = build_context(source="test_source", payload={"key": "val"})
    
    assert "Current State" in context
    assert "test_source" in context
    assert '{"goal": "test"}' in context
