import pytest
from pathlib import Path
from src.skills.native.fs_tools import read_file, write_file, list_directory
from src.core.config import WORKSPACE_DIR

def test_write_read_file():
    test_file = "test_doc.txt"
    content = "Hello World"
    
    # Write
    result = write_file.invoke({"path": test_file, "content": content})
    assert "Successfully wrote" in result
    
    # Read
    read_content = read_file.invoke({"path": test_file})
    assert read_content == content
    
    # Cleanup
    (WORKSPACE_DIR / test_file).unlink()

def test_path_guard_violation():
    # Try to write outside workspace
    result = write_file.invoke({"path": "../outside.txt", "content": "hack"})
    assert "Error" in result
    assert "Access Denied" in result or "Invalid path" in result or "outside workspace" in result

def test_list_directory():
    result = list_directory.invoke({"path": "."})
    assert isinstance(result, str)
