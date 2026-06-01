import pytest
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))


@pytest.fixture
def mock_mcp_client():
    """Provide a mock MCP client for testing"""
    from unittest.mock import AsyncMock
    
    mcp = AsyncMock()
    return mcp
