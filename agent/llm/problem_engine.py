"""Problem Statement Engine for Hybrid AI-Enhanced Auditor.

Converts natural language problem statements (and optional code files)
into FormalSpec Pydantic models using LLM structured output.
"""

import ast
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from agent.llm.config import LLMConfig, get_config
from agent.llm.providers import create_provider
from agent.llm.prompts import build_problem_engine_prompt
from agent.schemas.formal_spec import (
    AlgorithmTarget,
    Constraint,
    ConstraintType,
    EdgeCase,
    FormalInvariant,
    FormalSpec,
    get_default_spec,
)

logger = logging.getLogger(__name__)


class ProblemStatementEngine:
    """Engine for extracting formal specifications from natural language."""

    def __init__(self, config: Optional[LLMConfig] = None):
        self.config = config or get_config()
        self._provider = create_provider(self.config.provider, self.config)

    async def extract(
        self,
        problem_statement: Optional[str] = None,
        code_path: Optional[Path] = None,
    ) -> FormalSpec:
        """Extract formal specification from problem statement and/or code file.

        Args:
            problem_statement: Natural language description of the problem
            code_path: Optional path to algorithm code file

        Returns:
            FormalSpec with algorithm type, invariants, constraints, edge cases
        """
        # Determine algorithm type from code if no problem statement
        code_content = None
        if code_path and code_path.exists():
            code_content = code_path.read_text(encoding="utf-8")

        if problem_statement:
            # Use LLM to extract formal spec from natural language
            return await self._extract_from_nl(problem_statement, code_content)
        elif code_content:
            # Fallback: deterministic extraction from code
            return await self._extract_from_code(code_content)
        else:
            # No input - return generic spec
            logger.warning("No problem statement or code provided, using generic spec")
            return get_default_spec(AlgorithmTarget.GENERIC)

    async def _extract_from_nl(
        self,
        problem_statement: str,
        code_content: Optional[str] = None,
    ) -> FormalSpec:
        """Extract formal spec using LLM from natural language."""
        prompt = build_problem_engine_prompt(problem_statement, code_content)

        try:
            model = self.config.get_model_for_task("problem_engine")
            spec = await self._provider.generate_structured(
                prompt=prompt,
                schema=FormalSpec,
                model=model,
                temperature=self.config.temperature,
            )
            logger.info(f"Successfully extracted formal spec: {spec.algorithm_type}")
            return spec
        except Exception as e:
            logger.warning(f"LLM extraction failed: {e}. Falling back to deterministic.")
            if self.config.enable_fallback:
                return await self._fallback_extract(problem_statement, code_content)
            raise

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
) -> FormalSpec:
    """Convenience function to extract formal spec."""
    engine = ProblemStatementEngine(config)
    return await engine.extract(problem_statement, code_path)