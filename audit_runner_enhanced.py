"""
Enhanced Audit Runner for Hybrid AI-Enhanced Algorithmic Auditor.

Orchestrates the full hybrid pipeline:
1. Problem Statement Engine (NL → FormalSpec)
2. Hybrid GEE Loop (Deterministic + LLM hypotheses)
3. Root Cause Analysis (LLM explanations + fixes)
4. Enhanced Audit Report with all artifacts

Usage:
    python audit_runner_enhanced.py --target HASH_TABLE --problem "Implement a session cache with TTL"
    python audit_runner_enhanced.py --target BST --code-file ./my_bst.py
    python audit_runner_enhanced.py --target HASH_TABLE --interactive
"""

import sys
import os
import json
import argparse
import asyncio
from typing import Dict, Any, List, Optional, Callable
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from agent.loop.audit_loop import AuditLoop
from agent.schemas.hypothesis import AlgorithmTarget
from agent.schemas.audit_report import EnhancedAuditReport, DetectionMatrix
from agent.schemas.formal_spec import FormalSpec, validate_spec_consistency
from agent.logger import AuditLogger
from agent.llm.config import LLMConfig, ProviderType, get_config, set_config
from agent.llm.problem_engine import ProblemStatementEngine, extract_formal_spec
from agent.llm.root_cause_analyzer import RootCauseAnalyzer, analyze_root_causes
from algorithms.hash_table import ChainingHashTable
from algorithms.bst import BinarySearchTree

# Mutantes de Tabla Hash
from mutants.hash_table_m1_hash import MutatedHashTableHashFailure
from mutants.hash_table_m2_rehash import MutatedHashTableRehashLoss
from mutants.hash_table_m3_delete import MutatedHashTableBrokenChain

# Mutantes de BST
from mutants.bst_m1_property import MutatedBSTOrderViolation
from mutants.bst_m2_successor import MutatedBSTSuccessorBug
from mutants.bst_m3_subtle_edge import MutatedBSTSubtleHeight


def get_instance_factory(target: AlgorithmTarget, is_mutant: bool = False, mutant_id: Optional[str] = None) -> Callable:
    """Get the appropriate instance factory for a target and mutant type."""

    if target == AlgorithmTarget.HASH_TABLE:
        if not is_mutant:
            return lambda: ChainingHashTable(initial_capacity=8, max_load_factor=0.75)

        mutant_factories = {
            "M1": lambda: MutatedHashTableHashFailure(initial_capacity=8, max_load_factor=0.75),
            "M2": lambda: MutatedHashTableRehashLoss(initial_capacity=4, max_load_factor=0.75),
            "M3": lambda: MutatedHashTableBrokenChain(initial_capacity=10, max_load_factor=10.0),
        }
        return mutant_factories.get(mutant_id, lambda: ChainingHashTable(initial_capacity=8, max_load_factor=0.75))

    elif target == AlgorithmTarget.BST:
        if not is_mutant:
            return lambda: BinarySearchTree()

        mutant_factories = {
            "M4": lambda: MutatedBSTOrderViolation(),
            "M5": lambda: MutatedBSTSuccessorBug(),
            "M6": lambda: MutatedBSTSubtleHeight(),
        }
        return mutant_factories.get(mutant_id, lambda: BinarySearchTree())

    # Generic fallback
    return lambda: BinarySearchTree()


def get_code_snippet(target: AlgorithmTarget, code_file: Optional[Path] = None) -> Optional[str]:
    """Get code snippet from file or built-in reference implementation."""
    if code_file and code_file.exists():
        from agent.llm.safety import read_code
        return read_code(code_file)

    # Return built-in reference code as fallback
    if target == AlgorithmTarget.HASH_TABLE:
        return '''class ChainingHashTable:
    def __init__(self, capacity=16, max_load_factor=0.75):
        self._table = [None] * capacity
        self._capacity = capacity
        self._size = 0
        self._max_load_factor = max_load_factor

    def _resize(self, new_capacity):
        old_table = self._table
        self._capacity = new_capacity
        self._table = [None] * new_capacity
        self._size = 0
        for bucket in old_table:
            if bucket:
                for entry in bucket:
                    if entry:
                        self.insert(entry.key, entry.value)

    def insert(self, key, value):
        pass

    def get(self, key):
        pass

    def delete(self, key):
        pass
'''
    elif target == AlgorithmTarget.BST:
        return '''class AVLNode:
    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.left = None
        self.right = None
        self.height = 1

class AVLTree:
    def insert(self, key, value):
        pass

    def delete(self, key):
        pass

    def search(self, key):
        pass

    def _rotate_left(self, z):
        pass

    def _rotate_right(self, z):
        pass

    def _get_height(self, node):
        return node.height if node else 0

    def _update_height(self, node):
        if node:
            node.height = 1 + max(self._get_height(node.left), self._get_height(node.right))
'''
    return None


async def run_enhanced_audit(
    target: AlgorithmTarget,
    problem_statement: Optional[str] = None,
    code_file: Optional[Path] = None,
    code_path: Optional[str] = None,  # Alias for code_file (string path)
    instance_factory: Optional[Callable] = None,
    llm_config: Optional[LLMConfig] = None,
    is_mutant: bool = False,
    mutant_id: Optional[str] = None,
    enable_hybrid: bool = True,
    verbose: bool = False,
    session_id: Optional[str] = None,
    run_id: Optional[str] = None,
    output_language: str = 'es',
    coverage_profile: str = 'standard',
    seed: Optional[int] = None,
    run_registry=None,
) -> EnhancedAuditReport:
    """
    Run the full enhanced audit pipeline.

    Args:
        target: Algorithm target (HASH_TABLE or BST)
        problem_statement: Natural language problem description
        code_file: Optional path to algorithm code file
        instance_factory: Factory function for creating algorithm instances
        llm_config: LLM configuration
        is_mutant: Whether auditing a mutant
        mutant_id: Mutant identifier if applicable
        enable_hybrid: Enable hybrid AI features
        verbose: Verbose output

    Returns:
        EnhancedAuditReport with formal spec, hypotheses, certificates, and root cause analyses
    """
    from agent.agents.elephant import ElephantOrchestrator
    from agent.events.bus import get_event_bus
    from agent.runs.registry import RunRegistry
    from agent.schemas.run_types import AuditRunOptions
    from agent.llm.safety import validate_inputs
    import uuid
    options = AuditRunOptions(output_language=output_language, coverage_profile=coverage_profile, seed=seed)
    validate_inputs(problem_statement)
    config = llm_config or get_config()
    if code_path and not code_file:
        code_file = Path(code_path)
    snippet = get_code_snippet(target, code_file)
    elephant = ElephantOrchestrator(target, instance_factory or get_instance_factory(target, is_mutant, mutant_id),
        options=options, llm_config=config, registry=run_registry or RunRegistry(get_event_bus()),
        session_id=session_id or str(uuid.uuid4()), run_id=run_id or str(uuid.uuid4()),
        problem_statement=problem_statement, code_path=code_file, code_snippet=snippet,
        enable_hybrid=enable_hybrid, is_mutant=is_mutant, mutant_id=mutant_id)
    report = await elephant.run()
    print(report.base_report.summary)
    return report


async def run_full_enhanced_audit(
    target_filter: Optional[str] = None,
    problem_statement: Optional[str] = None,
    code_file: Optional[Path] = None,
    llm_config: Optional[LLMConfig] = None,
    enable_hybrid: bool = True,
    verbose: bool = False,
    output_language: str = 'es',
    coverage_profile: str = 'standard',
    seed: Optional[int] = None,
    run_registry=None,
) -> Dict[str, Any]:
    """Run enhanced audit on reference implementations and all mutants."""
    from agent.schemas.run_types import AuditRunOptions
    AuditRunOptions(output_language=output_language, coverage_profile=coverage_profile, seed=seed)
    logger = AuditLogger()

    # Determine which targets to audit
    all_targets = [
        # Reference implementations
        {"id": "hash", "name": "ChainingHashTable (Referencia)", "target": AlgorithmTarget.HASH_TABLE, "is_mutant": False, "mutant_id": None},
        {"id": "bst", "name": "BinarySearchTree (Referencia)", "target": AlgorithmTarget.BST, "is_mutant": False, "mutant_id": None},
        # Hash Table Mutants
        {"id": "m1", "name": "Mutante 1 (Colapso de Hash)", "target": AlgorithmTarget.HASH_TABLE, "is_mutant": True, "mutant_id": "M1"},
        {"id": "m2", "name": "Mutante 2 (Pérdida en Rehash)", "target": AlgorithmTarget.HASH_TABLE, "is_mutant": True, "mutant_id": "M2"},
        {"id": "m3", "name": "Mutante 3 (Cadena Rota en Delete)", "target": AlgorithmTarget.HASH_TABLE, "is_mutant": True, "mutant_id": "M3"},
        # BST Mutants
        {"id": "m4", "name": "Mutante 4 (Violación Propiedad BST)", "target": AlgorithmTarget.BST, "is_mutant": True, "mutant_id": "M4"},
        {"id": "m5", "name": "Mutante 5 (Error de Sucesor en Delete)", "target": AlgorithmTarget.BST, "is_mutant": True, "mutant_id": "M5"},
        {"id": "m6", "name": "Mutante 6 (Error Sutil Altura)", "target": AlgorithmTarget.BST, "is_mutant": True, "mutant_id": "M6"},
    ]

    if target_filter:
        tf = target_filter.lower()
        all_targets = [t for t in all_targets if tf in t["id"] or tf in t["name"].lower()]
        if not all_targets:
            print(f"[!] No se encontraron objetivos que coincidan con '{target_filter}'.")
            return {}

    total_matrix = DetectionMatrix(
        true_positives=0,
        false_positives=0,
        false_negatives=0,
        true_negatives=0
    )

    enhanced_reports = []

    for item in all_targets:
        print(f"\n{'='*80}")
        print(f"AUDITANDO: {item['name']}")
        print(f"{'='*80}")

        instance_factory = get_instance_factory(item["target"], item["is_mutant"], item["mutant_id"])

        # Only use problem statement/code file for the first reference implementation
        # For mutants, use default spec
        current_problem = problem_statement if not item["is_mutant"] and item["id"] in ("hash", "bst") else None
        current_code_file = code_file if not item["is_mutant"] and item["id"] in ("hash", "bst") else None

        try:
            enhanced_report = await run_enhanced_audit(
                target=item["target"],
                problem_statement=current_problem,
                code_file=current_code_file,
                instance_factory=instance_factory,
                llm_config=llm_config,
                is_mutant=item["is_mutant"],
                mutant_id=item["mutant_id"],
                enable_hybrid=enable_hybrid,
                verbose=verbose,
                output_language=output_language, coverage_profile=coverage_profile,
                seed=seed, run_registry=run_registry,
            )
            enhanced_reports.append({
                "target_id": item["id"],
                "name": item["name"],
                "report": enhanced_report.model_dump()
            })

            # Consolidate matrix
            m = enhanced_report.base_report.detection_matrix
            total_matrix.true_positives += m.true_positives
            total_matrix.false_positives += m.false_positives
            total_matrix.false_negatives += m.false_negatives
            total_matrix.true_negatives += m.true_negatives

        except Exception as e:
            from agent.llm.errors import public_error
            print(f"[!] Error auditing {item['name']}: {public_error(e)}")

    # Print consolidated matrix
    print("\n" + "=" * 80)
    print("MATRIZ DE CONFUSIÓN CONSOLIDADA DEL BANCO DE MUTANTES (HÍBRIDA)")
    print("=" * 80)
    print(f"  VP - Mutantes detectados correctamente: {total_matrix.true_positives}")
    print(f"  FP - Código sano marcado como erróneo  : {total_matrix.false_positives}")
    print(f"  FN - Mutantes no detectados           : {total_matrix.false_negatives}")
    print(f"  VN - Código sano aprobado formalmente : {total_matrix.true_negatives}")

    precision = total_matrix.true_positives / (total_matrix.true_positives + total_matrix.false_positives) if (total_matrix.true_positives + total_matrix.false_positives) > 0 else 0
    recall = total_matrix.true_positives / (total_matrix.true_positives + total_matrix.false_negatives) if (total_matrix.true_positives + total_matrix.false_negatives) > 0 else 0

    print(f"\n  Tasa de Detección de Mutantes (Recall): {recall * 100:.1f}%")
    print(f"  Precisión de Validación Determinista  : {precision * 100:.1f}%")
    print("=" * 80)

    return {
        "reports": enhanced_reports,
        "matrix": total_matrix.model_dump(),
        "precision": precision,
        "recall": recall
    }


def main():
    parser = argparse.ArgumentParser(
        description="Ejecutor de Auditoría Algorítmica Híbrida (Problem Statement + GEE + Root Cause)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Audit with natural language problem statement
  python audit_runner_enhanced.py --target HASH_TABLE --problem "Implement a session cache with TTL using a hash table. Sessions expire after 30 minutes."

  # Audit with code file upload
  python audit_runner_enhanced.py --target BST --code-file ./my_bst.py

  # Full mutant bank audit with hybrid features
  python audit_runner_enhanced.py --full --provider ollama --model qwen2.5-coder:14b

  # Specific mutant with hybrid analysis
  python audit_runner_enhanced.py --target HASH_TABLE --mutant M1 --problem "Hash table with resize"
        """
    )

    # Target selection
    parser.add_argument(
        "--target", "-t",
        type=str,
        choices=["HASH_TABLE", "BST", "hash", "bst"],
        default=None,
        help="Algorithm target to audit"
    )

    parser.add_argument(
        "--mutant", "-m",
        type=str,
        choices=["M1", "M2", "M3", "M4", "M5", "M6"],
        default=None,
        help="Specific mutant to audit (requires --target)"
    )

    parser.add_argument(
        "--full",
        action="store_true",
        help="Run full audit on all reference implementations and mutants"
    )

    # Problem statement inputs
    parser.add_argument(
        "--problem", "-p",
        type=str,
        default=None,
        help="Natural language problem statement for Problem Statement Engine"
    )

    parser.add_argument(
        "--code-file", "-c",
        type=str,
        default=None,
        help="Path to algorithm code file for extraction"
    )

    # LLM Configuration
    parser.add_argument(
        "--provider",
        type=str,
        choices=["ollama", "omniroute", "auto"],
        default="auto",
        help="LLM provider to use"
    )

    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Model name override (e.g., qwen2.5-coder:14b)"
    )

    parser.add_argument(
        "--no-hybrid",
        action="store_true",
        help="Disable hybrid AI features (deterministic only)"
    )

    parser.add_argument(
        "--no-fallback",
        action="store_true",
        help="Disable deterministic fallback when LLM fails"
    )

    parser.add_argument(
        "--temperature",
        type=float,
        default=0.1,
        help="LLM temperature (default: 0.1 for structured output)"
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="Request timeout in seconds (default: 120)"
    )

    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Verbose output showing GEE loop details"
    )

    def unsigned_seed(value):
        try:
            parsed = int(value)
            if not 0 <= parsed < 2**64:
                raise ValueError()
            return parsed
        except ValueError:
            raise argparse.ArgumentTypeError('seed must be an unsigned 64-bit integer') from None
    parser.add_argument('--output-language', choices=['es', 'en'], default='es')
    parser.add_argument('--coverage-profile', choices=['standard', 'legacy'], default='standard')
    parser.add_argument('--seed', type=unsigned_seed, default=None)
    args = parser.parse_args()

    # Build LLM config
    provider_map = {
        "ollama": ProviderType.OLLAMA,
        "omniroute": ProviderType.OMNIROUTE,
        "auto": ProviderType.AUTO,
    }

    llm_config = LLMConfig(
        provider=provider_map[args.provider],
        default_model=args.model or "qwen2.5-coder:14b",
        problem_engine_model=args.model, hybrid_generator_model=args.model,
        root_cause_model=args.model, audit_report_model=args.model,
        timeout_seconds=args.timeout,
        temperature=args.temperature,
        enable_fallback=not args.no_fallback,
    )

    # Set as global config for convenience
    set_config(llm_config)

    # Parse target
    target = None
    if args.target:
        target_str = args.target.upper()
        target = AlgorithmTarget.HASH_TABLE if target_str in ("HASH_TABLE", "HASH") else AlgorithmTarget.BST

    # Run appropriate mode
    if args.full:
        print("Running full enhanced audit on all targets...")
        result = asyncio.run(run_full_enhanced_audit(
            target_filter=None,
            problem_statement=args.problem,
            code_file=Path(args.code_file) if args.code_file else None,
            llm_config=llm_config,
            enable_hybrid=not args.no_hybrid,
            verbose=args.verbose,
            output_language=args.output_language, coverage_profile=args.coverage_profile, seed=args.seed,
        ))
    elif target:
        enhanced_report = asyncio.run(run_enhanced_audit(
            target=target, problem_statement=args.problem,
            code_file=Path(args.code_file) if args.code_file else None,
            llm_config=llm_config, is_mutant=bool(args.mutant), mutant_id=args.mutant,
            enable_hybrid=not args.no_hybrid, verbose=args.verbose,
            output_language=args.output_language, coverage_profile=args.coverage_profile, seed=args.seed,
        ))
    else:
        parser.print_help()
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())