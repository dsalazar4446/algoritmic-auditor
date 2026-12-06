"""Hybrid Hypothesis Generator for Hybrid AI-Enhanced Auditor.

Augments the existing deterministic Generator with LLM-generated semantic hypotheses.
Merges, deduplicates, and ranks hypotheses from both sources.
"""

import logging
from typing import Any, List, Optional

from pydantic import Field, ValidationError

from agent.llm.safety import SafetyViolation

from agent.llm.config import LLMConfig, get_config
from agent.llm.providers import create_provider, LLMProvider
from agent.llm.consumer import ProviderConsumer, owned_operation
from agent.schemas.run_types import OutputLanguage
from agent.llm.prompts import build_hybrid_generator_prompt, build_system_prompt
from agent.schemas.formal_spec import (
    FormalSpec, LLMOutputModel, OutputText, validate_spec_consistency,
)
from agent.schemas.hypothesis import (
    AuditHypothesis,
    HypothesisSet,
    HypothesisSource,
    HypothesisType,
)

logger = logging.getLogger(__name__)


class LLMHypothesisProposal(LLMOutputModel):
    """Model-authored content only; identity and authority belong to the server."""

    hypothesis_type: HypothesisType = Field(strict=False)
    statement: OutputText
    formal_invariant: OutputText
    test_strategy: OutputText
    confidence: float = Field(ge=0.0, le=1.0)
    priority: int = Field(ge=1, le=10)


class LLMHypothesisBatch(LLMOutputModel):
    hypotheses: List[LLMHypothesisProposal] = Field(min_length=1, max_length=20)


class LLMHypothesisAugmenter(ProviderConsumer):
    """Generates LLM-based semantic hypotheses to augment deterministic ones."""

    def __init__(self, config: Optional[LLMConfig] = None, *, provider: LLMProvider | None = None, output_language: OutputLanguage = 'es'):
        self.config = config or get_config()
        self._set_provider(provider, output_language, create_provider)

    @owned_operation
    async def generate(
        self,
        formal_spec: FormalSpec,
        code_snippet: str,
        max_hypotheses: int = 5,
        *, coverage_summary: dict | None = None,
    ) -> List[AuditHypothesis]:
        """Generate LLM hypotheses for the given spec and code.

        Args:
            formal_spec: Formal specification from Problem Statement Engine
            code_snippet: Target algorithm source code
            max_hypotheses: Maximum number of hypotheses to generate

        Returns:
            List of LLM-generated AuditHypothesis objects
        """
        prompt = build_hybrid_generator_prompt(
            formal_spec.to_dict(), code_snippet, data_only=True, coverage_summary=coverage_summary,
        )

        try:
            model = self.config.get_task_model_override("hybrid_generator")
            result = await self._provider.generate_structured(
                prompt=prompt,
                schema=LLMHypothesisBatch,
                system_prompt=build_system_prompt('hybrid_generator', self.output_language),
                model=model,
                temperature=self.config.temperature,
            )

            # Revalidate the complete batch before truncation or server enrichment.
            result = LLMHypothesisBatch(hypotheses=result.hypotheses)
            hypotheses = []
            for i, h_data in enumerate(result.hypotheses[:max_hypotheses]):
                hypothesis = AuditHypothesis(
                    id=f"LLM-{formal_spec.algorithm_type.value}-{i+1:02d}",
                    target=formal_spec.algorithm_type,
                    hypothesis_type=h_data.hypothesis_type,
                    statement=h_data.statement,
                    formal_invariant=h_data.formal_invariant,
                    test_strategy=h_data.test_strategy,
                    source=HypothesisSource.LLM,
                    confidence=h_data.confidence,
                    priority=h_data.priority,
                    metadata={"llm_generated": True, "model": model},
                )
                hypotheses.append(hypothesis)

            if not hypotheses:
                raise ValueError("Empty hypothesis batch")
            logger.info(f"Generated {len(hypotheses)} LLM hypotheses")
            return hypotheses

        except SafetyViolation:
            raise
        except ValidationError:
            raise SafetyViolation("output_contract", status_code=400) from None
        except Exception as e:
            logger.warning("LLM hypothesis generation failed")
            if self.config.enable_fallback:
                return self._fallback_hypotheses(formal_spec, code_snippet, max_hypotheses)
            from agent.llm.errors import stage_error
            raise stage_error(e, "la generación de hipótesis") from None

    def _fallback_hypotheses(
        self,
        formal_spec: FormalSpec,
        code_snippet: str,
        max_hypotheses: int,
    ) -> List[AuditHypothesis]:
        """Deterministic fallback hypotheses when LLM unavailable."""
        hypotheses = []

        # Generate basic semantic hypotheses based on algorithm type
        if formal_spec.algorithm_type.value == "HASH_TABLE":
            fallback = [
                {
                    "statement": "Resize operation preserves all key-value pairs",
                    "formal_invariant": "forall k in old_keys: get(k) after resize == get(k) before resize",
                    "test_strategy": "Insert N items to trigger resize, verify all accessible",
                    "hypothesis_type": HypothesisType.SEMANTIC_INVARIANT,
                    "confidence": 0.8,
                    "priority": 5,
                },
                {
                    "statement": "Expired entries are cleaned up during operations",
                    "formal_invariant": "size == count(entries where not expired)",
                    "test_strategy": "Insert with TTL, wait for expiry, trigger operation, verify cleanup",
                    "hypothesis_type": HypothesisType.SEMANTIC_INVARIANT,
                    "confidence": 0.7,
                    "priority": 4,
                },
                {
                    "statement": "Concurrent operations maintain consistency",
                    "formal_invariant": "No data corruption under concurrent access",
                    "test_strategy": "Run concurrent inserts/lookups, verify consistency",
                    "hypothesis_type": HypothesisType.CONCURRENCY_HAZARD,
                    "confidence": 0.6,
                    "priority": 3,
                },
            ]
        elif formal_spec.algorithm_type.value == "BST":
            fallback = [
                {
                    "statement": "Tree rebalances after delete operations",
                    "formal_invariant": "height <= 2 * log2(size + 1) after any delete sequence",
                    "test_strategy": "Insert sorted, delete alternating, verify height bound",
                    "hypothesis_type": HypothesisType.SEMANTIC_INVARIANT,
                    "confidence": 0.8,
                    "priority": 5,
                },
                {
                    "statement": "Delete with two children preserves BST ordering",
                    "formal_invariant": "forall n: left.keys < n.key < right.keys after delete",
                    "test_strategy": "Build tree, delete root with two children, verify inorder",
                    "hypothesis_type": HypothesisType.SEMANTIC_INVARIANT,
                    "confidence": 0.75,
                    "priority": 5,
                },
                {
                    "statement": "Parent pointers maintained after rotations",
                    "formal_invariant": "child.parent == node for all parent-child pairs",
                    "test_strategy": "Perform rotations, verify all parent pointers correct",
                    "hypothesis_type": HypothesisType.SEMANTIC_INVARIANT,
                    "confidence": 0.7,
                    "priority": 4,
                },
            ]
        else:
            fallback = []

        for i, h_data in enumerate(fallback[:max_hypotheses]):
            hypothesis = AuditHypothesis(
                id=f"FB-{formal_spec.algorithm_type.value}-{i+1:02d}",
                target=formal_spec.algorithm_type,
                hypothesis_type=h_data["hypothesis_type"],
                statement=h_data["statement"],
                formal_invariant=h_data["formal_invariant"],
                test_strategy=h_data["test_strategy"],
                source=HypothesisSource.LLM,  # Mark as fallback LLM
                confidence=h_data["confidence"],
                priority=h_data["priority"],
                metadata={"fallback": True},
            )
            hypotheses.append(hypothesis)

        logger.info(f"Generated {len(hypotheses)} fallback hypotheses")
        return hypotheses


class HybridGenerator:
    """Combines deterministic and LLM hypothesis generation."""

    def __init__(
        self,
        deterministic_generator: Any,  # The existing Generator class
        llm_augmenter: Optional[LLMHypothesisAugmenter] = None,
        config: Optional[LLMConfig] = None,
    ):
        self.deterministic_generator = deterministic_generator
        self.llm_augmenter = llm_augmenter or LLMHypothesisAugmenter(config)
        self.config = config or get_config()

    async def generate_hypotheses(
        self,
        target: Any,  # AlgorithmTarget
        formal_spec: FormalSpec,
        code_snippet: str,
        iteration: int = 1,
        max_total_hypotheses: int = 10,
    ) -> HypothesisSet:
        """Generate combined hypothesis set from deterministic + LLM sources.

        Args:
            target: Algorithm target (HASH_TABLE or BST)
            formal_spec: Formal specification
            code_snippet: Target algorithm code
            iteration: Current GEE iteration number
            max_total_hypotheses: Maximum total hypotheses to return

        Returns:
            HypothesisSet with merged, deduplicated, ranked hypotheses
        """
        validate_spec_consistency(formal_spec, target)
        hypothesis_set = HypothesisSet()

        # 1. Generate deterministic hypotheses (existing logic)
        det_hypotheses = [self.deterministic_generator.generate_hypothesis(iteration=iteration)]

        # Convert to AuditHypothesis with deterministic source
        for h in det_hypotheses:
            audit_hyp = AuditHypothesis(
                id=h.id,
                target=h.target,
                hypothesis_type=HypothesisType(h.hypothesis_type.value),
                statement=h.statement,
                formal_invariant=h.formal_invariant,
                test_strategy=h.test_strategy,
                source=HypothesisSource.DETERMINISTIC,
                confidence=1.0,  # Deterministic hypotheses have full confidence
                priority=10,  # Higher priority than LLM to ensure iteration-specific hypotheses are tested first
                metadata=h.metadata,
            )
            hypothesis_set.add(audit_hyp)

        logger.info(f"Added {len(hypothesis_set.get_deterministic())} deterministic hypotheses")

        # 2. Generate LLM hypotheses
        max_llm = max_total_hypotheses - len(hypothesis_set)
        if max_llm > 0:
            llm_hypotheses = await self.llm_augmenter.generate(
                formal_spec=formal_spec,
                code_snippet=code_snippet,
                max_hypotheses=max_llm,
            )

            for h in llm_hypotheses:
                # Lower priority for LLM hypotheses to ensure deterministic iteration-specific ones are tested first
                h.priority = min(h.priority, 5)
                hypothesis_set.add(h)

            logger.info(f"Added {len(hypothesis_set.get_llm_generated())} LLM hypotheses")

        # 3. Sort by priority and confidence
        sorted_hypotheses = hypothesis_set.get_sorted_by_priority()

        # 4. Limit to max_total_hypotheses
        final_hypotheses = sorted_hypotheses[:max_total_hypotheses]

        result = HypothesisSet()
        result.hypotheses = final_hypotheses

        logger.info(f"Final hypothesis set: {len(result)} total "
                   f"({len(result.get_deterministic())} deterministic, "
                   f"{len(result.get_llm_generated())} LLM)")

        return result


def create_hybrid_generator(
    deterministic_generator: Any,
    config: Optional[LLMConfig] = None,
) -> HybridGenerator:
    """Factory function to create hybrid generator."""
    return HybridGenerator(deterministic_generator, config=config)
