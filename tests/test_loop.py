import pytest
from unittest.mock import MagicMock, patch
from src.core.loop import MainLoop

@patch("src.core.loop.redis.from_url")
def test_loop_queue_check(mock_redis):
    # Setup mock
    mock_client = MagicMock()
    mock_redis.return_value = mock_client
    
    loop = MainLoop()
    
    # Case 1: Empty
    mock_client.llen.return_value = 0
    assert loop._is_queue_empty() is True
    
    # Case 2: Not Empty
    mock_client.llen.return_value = 5
    assert loop._is_queue_empty() is False
