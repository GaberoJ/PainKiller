import os
from dataclasses import dataclass


@dataclass
class AgentConfig:
    """Configuration for the AI agent"""
    
    mcp_server_url: str = None
    
    llm_provider: str = None
    llm_model: str = None
    openai_api_key: str = None
    openai_api_base: str = None
    gigachat_credentials: str = None
    
    max_steps: int = None
    max_tokens: int = None
    
    retry_attempts: int = None
    retry_backoff: float = None
    
    def __post_init__(self):
        """Initialize with environment variables"""
        if self.mcp_server_url is None:
            self.mcp_server_url = os.getenv("MCP_SERVER_URL", "http://mcp-server:5001")
        
        if self.llm_provider is None:
            self.llm_provider = os.getenv("LLM_PROVIDER", "dummy").lower()
        
        if self.llm_model is None:
            self.llm_model = os.getenv("LLM_MODEL", "gpt-4.1-nano-2025-04-14")
        
        if self.openai_api_key is None:
            self.openai_api_key = os.getenv("OPENAI_API_KEY", "")

        if self.openai_api_base is None:
            self.openai_api_base = os.getenv("OPENAI_API_BASE", "")

        if self.gigachat_credentials is None:
            self.gigachat_credentials = os.getenv("GIGACHAT_CREDENTIALS", "")
        
        if self.max_steps is None:
            self.max_steps = int(os.getenv("MAX_STEPS", "200"))
        
        if self.max_tokens is None:
            self.max_tokens = int(os.getenv("MAX_TOKENS", "5000"))
        
        if self.retry_attempts is None:
            self.retry_attempts = int(os.getenv("RETRY_ATTEMPTS", "2"))
        
        if self.retry_backoff is None:
            self.retry_backoff = float(os.getenv("RETRY_BACKOFF", "1.0"))
        
    
    def validate(self):
        """Validate configuration"""
        if self.llm_provider not in ["dummy", "openai", "gigachat"]:
            raise ValueError(f"Unknown LLM provider: {self.llm_provider}")
        
        if self.llm_provider == "openai" and not self.openai_api_key and not self.openai_api_base:
            raise ValueError("OPENAI_API_KEY or OPENAI_API_BASE not set for openai provider")
        
        if self.llm_provider == "gigachat" and not self.openai_api_key and not self.openai_api_base:
            raise ValueError("GIGACHAT_CREDENTIALS not set for gigachat provider")
        
        if self.max_steps <= 0:
            raise ValueError(f"max_steps must be > 0, got {self.max_steps}")
        
        if self.max_tokens <= 0:
            raise ValueError(f"max_tokens must be > 0, got {self.max_tokens}")
