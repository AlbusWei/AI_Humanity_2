import pytest
from unittest.mock import MagicMock, patch
from watchdog.events import FileSystemEvent
from src.io_bus.adapters.file_watcher import InboxHandler

@patch("src.io_bus.adapters.file_watcher.execute_cycle")
def test_inbox_modification_triggers_planner(mock_execute_cycle):
    # Setup
    handler = InboxHandler()
    mock_event = FileSystemEvent(src_path="path/to/workspace/inbox.txt")
    mock_event.is_directory = False
    mock_event.event_type = "modified" # Watchdog events usually have types
    
    # Execute
    handler.on_modified(mock_event)
    
    # Verify
    mock_execute_cycle.delay.assert_called_once_with(
        source="file_watcher", 
        payload={"event": "inbox_modified"}
    )

@patch("src.io_bus.adapters.file_watcher.execute_cycle")
def test_other_file_ignored(mock_execute_cycle):
    # Setup
    handler = InboxHandler()
    mock_event = FileSystemEvent(src_path="path/to/workspace/other.txt")
    mock_event.is_directory = False
    
    # Execute
    handler.on_modified(mock_event)
    
    # Verify
    mock_execute_cycle.delay.assert_not_called()
