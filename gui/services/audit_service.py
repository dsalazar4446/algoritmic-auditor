import asyncio
import json
import os
from typing import Dict, Any, Optional
from audit_runner import run_full_audit

class AuditService:
    @staticmethod
    async def run_audit(target: str) -> Dict[str, Any]:
        # Run audit in a separate thread to not block the FastAPI event loop
        loop = asyncio.get_event_loop()
        # run_full_audit expects target_filter (hash, bst, m1-m6), convert target
        target_lower = target.lower()
        if target_lower == "hash_table":
            target_filter = "hash"
        elif target_lower == "bst":
            target_filter = "bst"
        else:
            target_filter = target_lower

        result = await loop.run_in_executor(None, run_full_audit, target_filter)

        # Extract summary and matrix from the first report
        if result.get("reports"):
            first_report = result["reports"][0]
            summary = first_report.get("summary", "Sin resumen")
            matrix = result.get("matrix", {})
            return {"summary": summary, "detection_matrix": matrix}
        return {"summary": "No results", "detection_matrix": {}}

    @staticmethod
    async def run_enhanced_audit(
        target: str,
        problem_statement: Optional[str] = None,
        code_path: Optional[str] = None,
        provider: str = "auto",
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Run enhanced audit with LLM integration."""
        # Import here to avoid circular imports
        from audit_runner_enhanced import run_enhanced_audit as run_enhanced
        from agent.schemas.formal_spec import AlgorithmTarget
        from agent.llm.config import LLMConfig, ProviderType

        # Parse target
        target_enum = AlgorithmTarget(target.upper())

        # Build LLM config
        provider_map = {
            "ollama": ProviderType.OLLAMA,
            "omniroute": ProviderType.OMNIROUTE,
            "auto": ProviderType.AUTO,
        }
        llm_config = LLMConfig(provider=provider_map.get(provider, ProviderType.AUTO))
        if model:
            llm_config = LLMConfig(
                provider=provider_map.get(provider, ProviderType.AUTO),
                model_overrides={
                    "problem_engine": model,
                    "hybrid_generator": model,
                    "root_cause_analyzer": model,
                }
            )

        # Run enhanced audit
        report = await run_enhanced(
            target=target_enum,
            problem_statement=problem_statement,
            code_path=code_path,
            llm_config=llm_config,
            verbose=False,
        )

        # Convert to dict for JSON response
        return report.model_dump()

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
