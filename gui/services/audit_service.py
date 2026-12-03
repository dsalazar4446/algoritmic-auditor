import asyncio
import json
import os
from typing import Dict, Any
from audit_runner import run_full_audit

class AuditService:
    @staticmethod
    async def run_audit(target: str) -> Dict[str, Any]:
        # Run audit in a separate thread to not block the FastAPI event loop
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, run_full_audit, target)

    @staticmethod
    def get_last_logs():
        log_path = os.path.join(os.path.dirname(__file__), "../../logs/audit_events.jsonl")
        if not os.path.exists(log_path):
            return []

        logs = []
        with open(log_path, "r") as f:
            for line in f:
                logs.append(json.loads(line))
        return logs
