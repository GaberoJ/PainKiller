import logging
import json
from datetime import datetime

import os

logger = logging.getLogger(__name__)


class ToolCallLogger:
    """Логирование всех tool calls"""
    
    def __init__(self, log_file: str = "logs/tool_calls.jsonl"):
        self.log_file = log_file
    
    def log_tool_call(self, tool_name: str, arguments: dict, result: dict, step: int):
        """Логировать вызов tool'а"""
        
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "step": step,
            "tool": tool_name,
            "arguments": arguments,
            "result": result
        }
        
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.error(f"Failed to write tool call log: {e}")
