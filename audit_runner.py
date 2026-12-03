"""
Ejecutor Maestro de Auditoría Algorítmica (Audit Runner CLI).
Ejecuta el agente auditor sobre las implementaciones de referencia y los 6 mutantes.
Emite el dictamen formal, actualiza audit_events.jsonl y genera la matriz de detección.
"""
import sys
import os
import json
import argparse
from typing import Dict, Any, List, Optional

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from agent.loop.audit_loop import AuditLoop
from agent.schemas.hypothesis import AlgorithmTarget
from agent.schemas.audit_report import DetectionMatrix
from agent.logger import AuditLogger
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


def run_full_audit(target_filter: Optional[str] = None, verbose: bool = False) -> Dict[str, Any]:
    """Ejecuta la auditoría completa o filtrada del agente sobre estructuras sanas y mutantes."""
    logger = AuditLogger()
    print("=" * 80)
    print("SISTEMA DE AUDITORÍA ALGORÍTMICA - GRUPO 2 (BÚSQUEDA)")
    print("Ejecutando bucle GEE (Generador - Ejecutor - Evaluador) con certificación formal")
    print("=" * 80)

    audit_targets = [
        # 1. Implementaciones de referencia (sanas)
        {
            "id": "hash",
            "name": "ChainingHashTable (Referencia)",
            "target": AlgorithmTarget.HASH_TABLE,
            "factory": lambda: ChainingHashTable(initial_capacity=8, max_load_factor=0.75),
            "is_mutant": False,
            "mutant_id": None
        },
        {
            "id": "bst",
            "name": "BinarySearchTree (Referencia)",
            "target": AlgorithmTarget.BST,
            "factory": lambda: BinarySearchTree(),
            "is_mutant": False,
            "mutant_id": None
        },
        # 2. Mutantes de Tabla Hash
        {
            "id": "m1",
            "name": "Mutante 1 (Colapso de Hash)",
            "target": AlgorithmTarget.HASH_TABLE,
            "factory": lambda: MutatedHashTableHashFailure(initial_capacity=8, max_load_factor=0.75),
            "is_mutant": True,
            "mutant_id": "M1"
        },
        {
            "id": "m2",
            "name": "Mutante 2 (Pérdida en Rehash)",
            "target": AlgorithmTarget.HASH_TABLE,
            "factory": lambda: MutatedHashTableRehashLoss(initial_capacity=4, max_load_factor=0.75),
            "is_mutant": True,
            "mutant_id": "M2"
        },
        {
            "id": "m3",
            "name": "Mutante 3 (Cadena Rota en Delete)",
            "target": AlgorithmTarget.HASH_TABLE,
            "factory": lambda: MutatedHashTableBrokenChain(initial_capacity=10, max_load_factor=10.0),
            "is_mutant": True,
            "mutant_id": "M3"
        },
        # 3. Mutantes de BST
        {
            "id": "m4",
            "name": "Mutante 4 (Violación Propiedad BST)",
            "target": AlgorithmTarget.BST,
            "factory": lambda: MutatedBSTOrderViolation(),
            "is_mutant": True,
            "mutant_id": "M4"
        },
        {
            "id": "m5",
            "name": "Mutante 5 (Error de Sucesor en Delete)",
            "target": AlgorithmTarget.BST,
            "factory": lambda: MutatedBSTSuccessorBug(),
            "is_mutant": True,
            "mutant_id": "M5"
        },
        {
            "id": "m6",
            "name": "Mutante 6 (Error Sutil Altura)",
            "target": AlgorithmTarget.BST,
            "factory": lambda: MutatedBSTSubtleHeight(),
            "is_mutant": True,
            "mutant_id": "M6"
        }
    ]

    if target_filter:
        tf = target_filter.lower()
        audit_targets = [t for t in audit_targets if tf in t["id"] or tf in t["name"].lower()]
        if not audit_targets:
            print(f"[!] No se encontraron objetivos que coincidan con '{target_filter}'.")
            return {}

    total_matrix = DetectionMatrix(
        true_positives=0,
        false_positives=0,
        false_negatives=0,
        true_negatives=0
    )

    reports = []

    for item in audit_targets:
        print(f"\n[+] Auditando: {item['name']}...")
        loop = AuditLoop(
            target=item["target"],
            instance_factory=item["factory"],
            is_mutant=item["is_mutant"],
            mutant_id=item["mutant_id"],
            min_iterations=2,
            max_iterations=3,
            logger=logger,
            verbose=verbose
        )
        report = loop.run()
        reports.append(report)

        # Consolidar matriz
        m = report.detection_matrix
        total_matrix.true_positives += m.true_positives
        total_matrix.false_positives += m.false_positives
        total_matrix.false_negatives += m.false_negatives
        total_matrix.true_negatives += m.true_negatives

        print(f"    Veredicto: {report.summary}")
        print(f"    Hallazgos detectados: {len(report.findings)}")

    print("\n" + "=" * 80)
    print("MATRIZ DE CONFUSIÓN CONSOLIDADA DEL BANCO DE MUTANTES")
    print("=" * 80)
    print(f"  Verdaderos Positivos (VP) - Mutantes detectados correctamente: {total_matrix.true_positives}")
    print(f"  Falsos Positivos       (FP) - Código sano marcado como erróneo : {total_matrix.false_positives}")
    print(f"  Falsos Negativos       (FN) - Mutantes no detectados           : {total_matrix.false_negatives}")
    print(f"  Verdaderos Negativos   (VN) - Código sano aprobado formalmente : {total_matrix.true_negatives}")

    total_mutantes = 6
    precision = total_matrix.true_positives / (total_matrix.true_positives + total_matrix.false_positives) if (total_matrix.true_positives + total_matrix.false_positives) > 0 else 0
    recall = total_matrix.true_positives / (total_matrix.true_positives + total_matrix.false_negatives) if (total_matrix.true_positives + total_matrix.false_negatives) > 0 else 0

    print(f"\n  Tasa de Detección de Mutantes (Recall): {recall * 100:.1f}%")
    print(f"  Precisión de Validación Determinista  : {precision * 100:.1f}%")
    print("=" * 80)

    return {
        "reports": [r.model_dump() for r in reports],
        "matrix": total_matrix.model_dump(),
        "precision": precision,
        "recall": recall
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ejecutor de Auditoría Algorítmica con Agentes GEE")
    parser.add_argument(
        "--target",
        "-t",
        type=str,
        default=None,
        help="Filtrar objetivo a auditar (ej: hash, bst, m1, m2, m3, m4, m5, m6)"
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Muestra el detalle paso a paso de cada iteración del bucle GEE (Proponer -> Ejecutar -> Verificar -> Refinar)"
    )
    args = parser.parse_args()

    run_full_audit(target_filter=args.target, verbose=args.verbose)
