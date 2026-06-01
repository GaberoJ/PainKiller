import pytest
from unittest.mock import Mock, AsyncMock
from src.agent_loop import AgentLoop, GameStats
from src.llm_client import FakeLLM, DummyProvider
from src.config import AgentConfig


class TestGameStats:
    """Tests for GameStats dataclass"""
    
    def test_game_stats_initialization(self):
        """GameStats initializes with default values"""
        stats = GameStats()
        
        assert stats.steps == 0
        assert stats.tokens_used == 0
        assert stats.victory == False
        assert stats.final_hp == 0
        assert stats.errors == 0


class TestAgentLoopInitialization:
    """Tests for AgentLoop initialization"""
    
    def test_agent_loop_init(self):
        """AgentLoop initializes correctly"""
        mcp = Mock()
        llm = FakeLLM([{"action": "move_player", "direction": "up"}])
        
        agent = AgentLoop(
            mcp_client=mcp,
            llm_client=llm,
            max_steps=100,
            max_tokens=5000,
            retry_attempts=2,
            retry_backoff=1.0
        )
        
        assert agent.mcp_client == mcp
        assert agent.llm_client == llm
        assert agent.max_steps == 100
        assert agent.max_tokens == 5000
        assert agent.stats.steps == 0

class TestPromptCreation:
    """Tests for prompt generation"""
    
    @pytest.fixture
    def agent(self):
        mcp = Mock()
        llm = FakeLLM([{"action": "move_player", "direction": "up"}])
        return AgentLoop(mcp, llm, 100, 5000, 2, 1.0)
    
    def test_create_prompt_contains_player_state(self, agent):
        """Prompt includes player state"""
        player_state = {
            "hp": 50,
            "max_hp": 100,
            "armor": 5,
            "fury": 3,
            "max_fury": 10,
            "sin": 2,
            "position": {'x': 5, 'y': 5},
            "inventory": []
        }
        
        game_map = {
            "width": 20,
            "height": 20,
            "mobs": [],
            "items": []
        }
        
        prompt = agent._create_prompt(player_state, game_map)
        
        assert "HP: 50/100" in prompt
        assert "armor" in prompt.lower()
        assert "[5, 5]" in prompt or "(5, 5)" in prompt
    
    def test_create_prompt_contains_mobs(self, agent):
        """Prompt includes mob information"""
        player_state = {
            "hp": 100,
            "max_hp": 100,
            "armor": 0,
            "fury": 0,
            "max_fury": 10,
            "sin": 0,
            "position": {'x': 0, 'y': 0},
            "inventory": []
        }
        
        game_map = {
            "width": 20,
            "height": 20,
            "mobs": [
                {
                    "id": 1,
                    "type": "gnarl",
                    "position": {'x': 10, 'y': 10},
                    "hp": 20,
                    "max_hp": 20
                }
            ],
            "items": []
        }
        
        prompt = agent._create_prompt(player_state, game_map)
        
        assert "Mob" in prompt or "mob" in prompt
        assert "gnarl" in prompt


class TestTokenEstimation:
    """Tests for token estimation"""
    
    @pytest.fixture
    def agent(self):
        mcp = Mock()
        llm = FakeLLM([{"action": "move_player", "direction": "up"}])
        return AgentLoop(mcp, llm, 100, 5000, 2, 1.0)
    
    def test_estimate_tokens_short_text(self, agent):
        """Estimate tokens for short text"""
        tokens = agent._estimate_tokens("hello world")
        
        assert tokens > 0
        assert tokens <= 10
    
    def test_estimate_tokens_longer_text(self, agent):
        """Estimate tokens for longer text"""
        text = " ".join(["word"] * 100)
        tokens = agent._estimate_tokens(text)
        
        assert tokens > 100


class TestAsyncGameFlow:
    """Tests for async game flow"""
    
    @pytest.mark.asyncio
    async def test_agent_stops_when_player_dies(self):
        """Agent stops when player HP reaches 0"""
        mcp = AsyncMock()
        mcp.list_tools = AsyncMock(return_value=[])
        
        # First state: alive, one enemy
        # Second state: dead
        mcp.call_tool = AsyncMock(side_effect=[
            mcp.list_tools,
            # get_player_state - step 1
            {"hp": 10, "max_hp": 100, "armor": 0, "fury": 5, "max_fury": 10, "sin": 0, "position": {'x': 0, 'y': 0}, "inventory": []},
            # get_map - step 1
            {"width": 20, "height": 20, "mobs": [{"id": 1, "position": {'x': 5, 'y': 5}, "hp": 10}], "items": []},
            # move_player result - step 1
            {"position": {'x': 1, 'y': 0}},
            # get_player_state - step 2
            {"hp": 0, "max_hp": 100, "armor": 0, "fury": 5, "max_fury": 10, "sin": 0, "position": {'x': 1, 'y': 0}, "inventory": []},
        ])
        
        llm = FakeLLM([{"action": "move_player", "direction": "up"}])
        
        agent = AgentLoop(mcp, llm, 100, 5000, 2, 1.0)
        stats = await agent.run()
        
        assert not stats.victory
        assert stats.final_hp == 0
    
    @pytest.mark.asyncio
    async def test_agent_stops_when_all_mobs_defeated(self):
        """Agent stops when all mobs defeated (victory)"""
        mcp = AsyncMock()
        mcp.list_tools = AsyncMock(return_value=[])
        
        mcp.call_tool = AsyncMock(side_effect=[
            mcp.list_tools,
            # get_player_state - step 1
            {"hp": 100, "max_hp": 100, "armor": 0, "fury": 5, "max_fury": 10, "sin": 0, "position": {'x': 0, 'y': 0}, "inventory": []},
            # get_map - step 1 (mobs exist)
            {"width": 20, "height": 20, "mobs": [{"id": 1, "position": {'x': 5, 'y': 5}, "hp": 10}], "items": []},
            # move_player result - step 1
            {"position": {'x': 1, 'y': 0}},
            # get_player_state - step 2
            {"hp": 100, "max_hp": 100, "armor": 0, "fury": 5, "max_fury": 10, "sin": 0, "position": {'x': 1, 'y': 0}, "inventory": []},
            # get_map - step 2 (no mobs = victory)
            {"width": 20, "height": 20, "mobs": [], "items": []},
        ])
        
        llm = FakeLLM([{"action": "move_player", "direction": "up"}])
        
        agent = AgentLoop(mcp, llm, 100, 5000, 2, 1.0)
        stats = await agent.run()
        
        assert stats.victory
        assert stats.final_hp == 100
    
    @pytest.mark.asyncio
    async def test_agent_respects_max_steps(self):
        """Agent stops when max_steps exceeded"""
        mcp = AsyncMock()
        mcp.list_tools = AsyncMock(return_value=[])
        
        # Always return state with mobs (no victory condition)
        mcp.call_tool = AsyncMock(side_effect=[
            mcp.list_tools,
            # Step 1
            {"hp": 100, "max_hp": 100, "armor": 0, "fury": 5, "max_fury": 10, "sin": 0, "position": {'x': 0, 'y': 0}, "inventory": []},
            {"width": 20, "height": 20, "mobs": [{"id": 1, "position": {'x': 5, 'y': 5}, "hp": 10}], "items": []},
            {"position": {'x': 1, 'y': 0}},
            # Step 2
            {"hp": 100, "max_hp": 100, "armor": 0, "fury": 5, "max_fury": 10, "sin": 0, "position": {'x': 1, 'y': 0}, "inventory": []},
            {"width": 20, "height": 20, "mobs": [{"id": 1, "position": {'x': 5, 'y': 5}, "hp": 10}], "items": []},
            {"position": {'x': 2, 'y': 0}},
            # Step 3
            {"hp": 100, "max_hp": 100, "armor": 0, "fury": 5, "max_fury": 10, "sin": 0, "position": {'x': 2, 'y': 0}, "inventory": []},
            {"width": 20, "height": 20, "mobs": [{"id": 1, "position": {'x': 5, 'y': 5}, "hp": 10}], "items": []},
            {"position": {'x': 3, 'y': 0}},
        ])
        
        llm = FakeLLM([{"action": "move_player", "direction": "up"}])
        
        agent = AgentLoop(mcp, llm, 3, 5000, 2, 1.0)
        stats = await agent.run()
        
        assert stats.steps == 3
        assert not stats.victory  # Max steps exceeded
    
    @pytest.mark.asyncio
    async def test_agent_with_safe_call_tool_fallback(self):
        """Agent handles tool call failures gracefully"""
        mcp = AsyncMock()
        mcp.list_tools = AsyncMock(return_value=[])
        
        # Simulate failures then success
        mcp.call_tool = AsyncMock(side_effect=[
            mcp.list_tools,
            # get_player_state - fails 2 times
            Exception("Connection error"),
            Exception("Connection error"),
            # get_player_state - succeeds second time
            {"hp": 100, "max_hp": 100, "armor": 0, "fury": 5, "max_fury": 10, "sin": 0, "position": {'x': 0, 'y': 0}, "inventory": []},
            # get_map
            {"width": 20, "height": 20, "mobs": [{"id": 1, "position": {'x': 5, 'y': 5}, "hp": 10}], "items": []},
            # move_player
            {"position": {'x': 1, 'y': 0}},
            # get_player_state
            {"hp": 100, "max_hp": 100, "armor": 0, "fury": 5, "max_fury": 10, "sin": 0, "position": {'x': 1, 'y': 0}, "inventory": []},
            # get_map - no mobs (victory)
            {"width": 20, "height": 20, "mobs": [], "items": []},
        ])
        
        llm = FakeLLM([{"action": "move_player", "direction": "up"}])
        
        agent = AgentLoop(mcp, llm, 100, 5000, 2, 0.1)  # Lower backoff for testing
        stats = await agent.run()
        
        assert stats.steps >= 1
        assert stats.errors >= 1


class TestFakeLLM:
    """Tests for FakeLLM provider"""
    
    def test_fake_llm_returns_sequence(self):
        """FakeLLM returns actions in sequence"""
        actions = [
            {"action": "move_player", "direction": "up"},
            {"action": "defend"},
            {"action": "skip_turn"}
        ]
        
        llm = FakeLLM(actions)
        
        for expected_action in actions:
            actual_action = llm.call("dummy prompt")
            assert actual_action == expected_action
    
    def test_fake_llm_cycles_sequence(self):
        """FakeLLM cycles through sequence when exhausted"""
        actions = [
            {"action": "move_player", "direction": "up"},
            {"action": "defend"}
        ]
        
        llm = FakeLLM(actions)
        
        # Call more times than sequence length
        responses = [llm.call("prompt") for _ in range(5)]
        
        # Should cycle: up, defend, up, defend, up
        assert responses[0] == actions[0]
        assert responses[1] == actions[1]
        assert responses[2] == actions[0]
        assert responses[3] == actions[1]
        assert responses[4] == actions[0]
    
    def test_fake_llm_name(self):
        """FakeLLM has correct name"""
        llm = FakeLLM([{"action": "defend"}])
        assert llm.name == "FakeLLM"


class TestDummyProvider:
    """Tests for DummyProvider"""
    
    def test_dummy_provider_returns_valid_dict(self):
        """DummyProvider returns valid action"""
        provider = DummyProvider()
        
        action = provider.call("dummy prompt")
        
        assert "action" in action
        assert action["action"] in ["move_player", "defend", "skip_turn"]
    
    def test_dummy_provider_name(self):
        """DummyProvider has correct name"""
        provider = DummyProvider()
        assert provider.name == "Dummy"


class TestAgentConfig:
    """Tests for configuration"""
    
    def test_config_default_values(self):
        """AgentConfig loads default values"""
        config = AgentConfig()
        
        assert config.llm_provider == "dummy"
        assert config.max_steps == 200
        assert config.max_tokens == 5000
        assert config.retry_attempts == 2
    
    def test_config_validate_unknown_provider(self):
        """Config validation fails for unknown provider"""
        config = AgentConfig(llm_provider="unknown")
        
        with pytest.raises(ValueError):
            config.validate()
    
    def test_config_validate_dummy_provider(self):
        """Config validation passes for dummy provider"""
        config = AgentConfig(llm_provider="dummy")
        config.validate()  # Should not raise


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
