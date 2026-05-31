import pytest
import os
import httpx

@pytest.mark.skipif(not os.getenv("GAME_SERVICE_URL"), reason="No backend URL")
@pytest.mark.asyncio
async def test_real_connection_to_backend():
    url = os.getenv("GAME_SERVICE_URL")
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{url}/health")
        assert response.status_code == 200