"""Root Cause Analyzer for Hybrid AI-Enhanced Auditor.

Explains audit findings in natural language and suggests concrete fixes.
Uses LLM to analyze findings against formal spec, code, and certificates.
"""

import logging
from typing import Any, Dict, List, Optional

from pydantic import ValidationError

from agent.llm.safety import SafetyViolation

from agent.llm.config import LLMConfig, get_config
from agent.llm.providers import create_provider, LLMProvider
from agent.llm.consumer import ProviderConsumer, owned_operation
from agent.schemas.run_types import OutputLanguage
from agent.llm.prompts import build_root_cause_prompt, build_system_prompt
from agent.schemas.audit_report import AuditFinding, RootCauseAnalysis
from agent.schemas.formal_spec import FormalSpec
from agent.schemas.verification import VerificationCertificate

logger = logging.getLogger(__name__)


class RootCauseAnalyzer(ProviderConsumer):
    """Analyzes audit findings to provide root cause explanations and fix suggestions."""

    def __init__(self, config: Optional[LLMConfig] = None, *, provider: LLMProvider | None = None, output_language: OutputLanguage = 'es'):
        self.config = config or get_config()
        self._set_provider(provider, output_language, create_provider)

    @owned_operation
    async def analyze(
        self,
        finding: AuditFinding,
        formal_spec: FormalSpec,
        code_snippet: str,
        certificates: List[VerificationCertificate],
        *, expected_finding_id: str | None = None,
    ) -> RootCauseAnalysis:
        """Analyze a single finding for root cause and fix suggestion.

        Args:
            finding: The audit finding to analyze
            formal_spec: Formal specification from Problem Statement Engine
            code_snippet: Target algorithm source code
            certificates: Verification certificates from the evaluator

        Returns:
            RootCauseAnalysis with explanation and fix suggestion
        """
        # Prepare prompt input - certificates are already included in finding
        # Build a combined certificate summary for the prompt
        cert_summary = {
            "certificate_type": "Combined",
            "valid": all(c.verdict.value == "ACCEPTED" for c in certificates),
            "violations": [v for c in certificates for v in c.violations],
            "metrics": {k: v for c in certificates for k, v in c.metrics.items()},
        }

        prompt = build_root_cause_prompt(
            finding=finding.to_dict(),
            certificate=cert_summary,
            code=code_snippet,
            formal_spec=formal_spec.to_dict(),
            data_only=True,
        )

        try:
            model = self.config.get_task_model_override("root_cause")
            result = await self._provider.generate_structured(
                prompt=prompt,
                schema=RootCauseAnalysis,
                system_prompt=build_system_prompt('root_cause', self.output_language),
                model=model,
                temperature=self.config.temperature,
            )

        except SafetyViolation:
            raise
        except ValidationError:
            raise SafetyViolation("output_contract", status_code=400) from None
        except Exception as error:
            logger.warning("root_cause analysis_failed")
            if self.config.enable_fallback:
                return self._fallback_analysis(finding, formal_spec, code_snippet, certificates)
            from agent.llm.errors import stage_error
            raise stage_error(error, "el análisis de causa raíz") from None

        # Identity rejection is not an availability failure and cannot fall back.
        if result.finding_id != (expected_finding_id if expected_finding_id is not None else finding.mutant_id):
            raise SafetyViolation("finding_identity", status_code=400) from None
        logger.info("root_cause analysis_success")
        return result

    async def analyze_all(
        self,
        findings: List[Dict[str, Any]],
        formal_spec: FormalSpec,
        code_snippet: str,
        certificates: List[VerificationCertificate],
    ) -> List[RootCauseAnalysis]:
        """Analyze multiple findings (batched or sequential)."""
        analyses = []
        for finding_dict in findings:
            # Convert dict to AuditFinding
            finding = AuditFinding(**finding_dict)
            analysis = await self.analyze(
                finding=finding,
                formal_spec=formal_spec,
                code_snippet=code_snippet,
                certificates=certificates,
            )
            analyses.append(analysis)
        return analyses

    def _fallback_analysis(
        self,
        finding: AuditFinding,
        formal_spec: FormalSpec,
        code_snippet: str,
        certificates: List[VerificationCertificate],
    ) -> RootCauseAnalysis:
        """Deterministic fallback analysis when LLM unavailable."""
        # Extract violated invariants from certificates
        violated_invariants = []
        for cert in certificates:
            if cert.verdict.value == "REFUTED":
                violated_invariants.extend(cert.violations)

        # Build explanation from certificate violations
        if violated_invariants:
            root_cause = f"Deterministic validator detected violations: {'; '.join(violated_invariants)}"
            violated = violated_invariants[0]
        else:
            root_cause = "Analysis unavailable - LLM provider failed and no certificate violations found"
            violated = "Unknown"

        # Try to extract counterexample info
        counterexample = finding.counterexample or {}
        if counterexample:
            ops = counterexample.get("operations", [])
            counterexample_explanation = (
                f"The counterexample shows that executing {len(ops)} operations "
                f"triggers the violation. Operations: {ops[:3]}..."
            )
        else:
            counterexample_explanation = "No counterexample data available"

        # Basic fix suggestion based on algorithm type
        if formal_spec.algorithm_type.value == "HASH_TABLE":
            suggested_fix = (
                "Review hash table resize logic and ensure all key-value pairs "
                "are correctly rehashed. Check load factor calculations and bucket "
                "management during resize operations."
            )
            patterns = ["resize_rehash_bug", "load_factor_calculation", "bucket_corruption"]
        elif formal_spec.algorithm_type.value == "BST":
            suggested_fix = (
                "Verify BST rotation logic maintains parent pointers and ordering. "
                "Check delete operation for two-children case (successor replacement). "
                "Ensure height invariants are maintained after mutations."
            )
            patterns = ["rotation_parent_pointer", "delete_two_children", "height_invariant"]
        else:
            suggested_fix = "Review algorithm implementation against formal specification invariants."
            patterns = ["unknown"]

        return RootCauseAnalysis(
            finding_id=finding.mutant_id or "unknown",
            root_cause=root_cause,
            violated_invariant=violated,
            counterexample_explanation=counterexample_explanation,
            suggested_fix=suggested_fix,
            fix_confidence=0.6,
            related_patterns=patterns,
            prevention_advice="Add formal specification and property-based testing to CI pipeline.",
        )


async def analyze_root_causes(
    findings: List[AuditFinding],
    formal_spec: FormalSpec,
    code_snippet: str,
    certificates: List[VerificationCertificate],
    config: Optional[LLMConfig] = None,
) -> List[RootCauseAnalysis]:
    """Convenience function to analyze root causes."""
    analyzer = RootCauseAnalyzer(config)
    # Convert findings to dict format
    findings_dict = [f.to_dict() for f in findings]
    return await analyzer.analyze_all(findings_dict, formal_spec, code_snippet, certificates)
