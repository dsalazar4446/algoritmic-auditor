"""Problem Statement Engine for Hybrid AI-Enhanced Auditor.

Converts natural language problem statements (and optional code files)
into FormalSpec Pydantic models using LLM structured output.
"""

import ast
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from agent.llm.config import LLMConfig, get_config
from agent.llm.providers import create_provider, LLMProvider
from agent.llm.consumer import ProviderConsumer, owned_operation
from agent.schemas.run_types import OutputLanguage
from agent.llm.prompts import build_problem_engine_prompt, build_system_prompt
from agent.schemas.formal_spec import (
    AlgorithmTarget,
    Constraint,
    ConstraintType,
    EdgeCase,
    FormalInvariant,
    FormalSpec,
    get_default_spec,
    validate_spec_consistency,
)

logger = logging.getLogger(__name__)


class ProblemStatementEngine(ProviderConsumer):
    """Engine for extracting formal specifications from natural language."""

    def __init__(self, config: Optional[LLMConfig] = None, *, provider: LLMProvider | None = None, output_language: OutputLanguage = 'es'):
        self.config = config or get_config()
        self._set_provider(provider, output_language, create_provider)

    @owned_operation
    async def extract(
        self,
        problem_statement: Optional[str] = None,
        code_path: Optional[Path] = None,
        *,
        expected_target: Optional[AlgorithmTarget] = None,
    ) -> FormalSpec:
        """Extract formal specification from problem statement and/or code file.

        Args:
            problem_statement: Natural language description of the problem
            code_path: Optional path to algorithm code file

        Returns:
            FormalSpec with algorithm type, invariants, constraints, edge cases
        """
        # Determine algorithm type from code if no problem statement
        from agent.llm.safety import validate_inputs, read_code
        validate_inputs(problem_statement)
        code_content = None
        if code_path and code_path.exists():
            code_content = read_code(code_path)

        if problem_statement:
            # Use LLM to extract formal spec from natural language
            spec = await self._extract_from_nl(problem_statement, code_content)
        elif code_content:
            # Fallback: deterministic extraction from code
            spec = await self._extract_from_code(code_content)
        else:
            # No input - return generic spec
            logger.warning("No problem statement or code provided, using generic spec")
            spec = get_default_spec(AlgorithmTarget.GENERIC)
        # Outside the LLM fallback handler: never conceal a mismatch with fallback.
        validate_spec_consistency(spec, expected_target)
        return spec

    async def _extract_from_nl(
        self,
        problem_statement: str,
        code_content: Optional[str] = None,
    ) -> FormalSpec:
        """Extract formal spec using LLM from natural language."""
        prompt = build_problem_engine_prompt(problem_statement, code_content, data_only=True)

        try:
            model = self.config.get_task_model_override("problem_engine")
            spec = await self._provider.generate_structured(
                prompt=prompt,
                schema=FormalSpec,
                system_prompt=build_system_prompt('problem_engine', self.output_language),
                model=model,
                temperature=self.config.temperature,
            )
            logger.info(f"Successfully extracted formal spec: {spec.algorithm_type}")
            return spec
        except Exception as e:
            from agent.llm.safety import SafetyViolation
            if isinstance(e, SafetyViolation):
                raise
            logger.warning("LLM specification extraction failed")
            if self.config.enable_fallback:
                return await self._fallback_extract(problem_statement, code_content)
            from agent.llm.errors import stage_error
            raise stage_error(e, "la especificación") from None

    async def _extract_from_code(self, code_content: str) -> FormalSpec:
        """Extract formal spec deterministically from code via AST analysis."""
        try:
            tree = ast.parse(code_content)
            return self._analyze_code_ast(tree, code_content)
        except Exception as e:
            logger.warning(f"AST analysis failed: {e}. Using generic spec.")
            return get_default_spec(AlgorithmTarget.GENERIC)

    def _analyze_code_ast(self, tree: ast.AST, code_content: str) -> FormalSpec:
        """Analyze AST to determine algorithm type and extract invariants."""
        # Look for class definitions that suggest algorithm type
        class_names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                class_names.append(node.name.lower())

        # Determine algorithm type from class names
        algorithm_type = AlgorithmTarget.GENERIC
        for name in class_names:
            if any(kw in name for kw in ["hash", "table", "map", "dict", "cache"]):
                algorithm_type = AlgorithmTarget.HASH_TABLE
                break
            elif any(kw in name for kw in ["bst", "tree", "node", "avl", "redblack"]):
                algorithm_type = AlgorithmTarget.BST
                break

        # Get base spec for detected type
        base_spec = get_default_spec(algorithm_type)

        # Try to extract specific constraints from code
        invariants = list(base_spec.invariants)
        constraints = list(base_spec.constraints)
        edge_cases = list(base_spec.edge_cases)

        # Look for constants that might be constraints
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        name = target.id.lower()
                        if "load_factor" in name or "max_load" in name:
                            # Found load factor constant
                            if isinstance(node.value, ast.Constant):
                                constraints.append(Constraint(
                                    name="max_load_factor_from_code",
                                    type=ConstraintType.BOUND,
                                    description=f"Max load factor from code: {node.value.value}",
                                    formal_expression=f"max_load_factor == {node.value.value}"
                                ))
                        elif "capacity" in name and "initial" in name:
                            if isinstance(node.value, ast.Constant):
                                constraints.append(Constraint(
                                    name="initial_capacity_from_code",
                                    type=ConstraintType.BOUND,
                                    description=f"Initial capacity from code: {node.value.value}",
                                    formal_expression=f"initial_capacity == {node.value.value}"
                                ))

        # Return enhanced spec
        return FormalSpec(
            algorithm_type=algorithm_type,
            invariants=invariants,
            constraints=constraints,
            edge_cases=edge_cases,
            complexity_requirements=base_spec.complexity_requirements,
            reference_implementation=code_content[:5000] if len(code_content) > 5000 else code_content,
            problem_statement=f"Extracted from code analysis (AST). Detected: {algorithm_type.value}"
        )

    async def _fallback_extract(
        self,
        problem_statement: str,
        code_content: Optional[str] = None,
    ) -> FormalSpec:
        """Deterministic fallback extraction when LLM fails."""
        # Simple keyword-based detection
        problem_lower = problem_statement.lower()
        algorithm_type = AlgorithmTarget.GENERIC

        if any(kw in problem_lower for kw in ["hash", "table", "map", "cache", "dictionary"]):
            algorithm_type = AlgorithmTarget.HASH_TABLE
        elif any(kw in problem_lower for kw in ["bst", "tree", "binary search", "avl", "red-black"]):
            algorithm_type = AlgorithmTarget.BST

        base_spec = get_default_spec(algorithm_type)

        # Extract simple constraints from problem statement
        constraints = list(base_spec.constraints)
        edge_cases = list(base_spec.edge_cases)

        # Look for numbers that might be bounds
        import re
        numbers = re.findall(r'\b(\d+(?:\.\d+)?)\s*(minutes?|seconds?|hours?|ms|mb|gb|kb|items?|elements?|nodes?|keys?)\b', problem_lower)
        for num, unit in numbers:
            constraints.append(Constraint(
                name=f"extracted_bound_{unit}",
                type=ConstraintType.BOUND,
                description=f"Extracted from problem: {num} {unit}",
                formal_expression=f"{unit}_bound == {num}"
            ))

        return FormalSpec(
            algorithm_type=algorithm_type,
            invariants=base_spec.invariants,
            constraints=constraints,
            edge_cases=edge_cases,
            complexity_requirements=base_spec.complexity_requirements,
            reference_implementation=code_content,
            problem_statement=problem_statement
        )


async def extract_formal_spec(
    problem_statement: Optional[str] = None,
    code_path: Optional[Path] = None,
    config: Optional[LLMConfig] = None,
    *,
    expected_target: Optional[AlgorithmTarget] = None,
) -> FormalSpec:
    """Extract a spec, optionally enforcing the caller-selected algorithm."""
    engine = ProblemStatementEngine(config)
    return await engine.extract(problem_statement, code_path, expected_target=expected_target)
