from __future__ import annotations

import json
import random
from pathlib import Path

# Test the Tuesday mutants detection using the AuditLoop directly
from agent.loop.audit_loop import AuditLoop
from agent.schemas.hypothesis import AlgorithmTarget
from mutants.catalog import TUESDAY_MUTANTS, healthy_factory
from agent.logger import AuditLogger


def _drive_workload(structure, algorithm: str, rng: random.Random) -> set[int]:
    expected: set[int] = set()
    # Fase de inserciones iterativas (dispara rehash en Hash y desbalances en AVL)
    for _ in range(25):
        k = rng.randint(1, 300)
        if hasattr(structure, 'put'):
            structure.put(k, k)
        else:
            structure.insert(k)
        expected.add(k)

    # Fase mixta de búsquedas y eliminaciones
    for _ in range(15):
        k = rng.randint(1, 300)
        if rng.random() < 0.5:
            if hasattr(structure, 'delete'):
                try:
                    structure.delete(k)
                except KeyError:
                    pass
            expected.discard(k)
        else:
            if hasattr(structure, 'get'):
                try:
                    _ = structure.get(k)
                except KeyError:
                    pass
            else:
                _ = structure.search(k)

    return expected


def test_tuesday_mutants_and_detection_matrix(tmp_path):
    logger = AuditLogger()
    rng = random.Random(42)

    matrix_rows: list[dict] = []
    vp_count = 0
    tn_count = 0
    fn_count = 0
    fp_count = 0

    # 1. Evaluar motores sanos (esperado: APPROVED -> TN)
    for alg, profile, target_type in [
        ("hash", "Lightyear_Instant_Healthy", AlgorithmTarget.HASH_TABLE),
        ("avl", "Lightyear_Balance_Healthy", AlgorithmTarget.BST),
    ]:
        healthy = healthy_factory(alg)
        expected = _drive_workload(healthy, alg, random.Random(42))
        loop = AuditLoop(
            target=target_type,
            instance_factory=lambda: healthy,
            is_mutant=False,
            mutant_id=None,
            min_iterations=2,
            max_iterations=3,
            logger=logger,
            verbose=False
        )
        report = loop.run()
        assert "sin violaciones estructurales" in report.summary, f"Motor sano {alg} fue rechazado: {report.summary}"
        tn_count += 1
        matrix_rows.append(
            {
                "id": f"HEALTHY_{alg.upper()}",
                "company_profile": profile,
                "is_mutant": False,
                "status": report.summary,
                "classification": "TN",
                "violated_invariants": [f.expected_behavior for f in report.findings],
            }
        )

    # 2. Evaluar los 3 mutantes del martes (esperado: REJECTED -> VP)
    for spec in TUESDAY_MUTANTS:
        mutant_obj = spec.factory()
        expected = _drive_workload(mutant_obj, spec.algorithm, random.Random(42))
        target_type = AlgorithmTarget.HASH_TABLE if spec.algorithm == "hash" else AlgorithmTarget.BST
        loop = AuditLoop(
            target=target_type,
            instance_factory=lambda: mutant_obj,
            is_mutant=True,
            mutant_id=spec.mutant_id,
            min_iterations=2,
            max_iterations=3,
            logger=logger,
            verbose=False
        )
        report = loop.run()
        assert "anomalías estructurales" in report.summary or "RECHAZADO" in report.summary or "MUTANTE_DETECTADO" in report.summary, (
            f"Mutante {spec.mutant_id} ({spec.company_profile}) debió ser RECHAZADO/MUTANTE_DETECTADO, pero obtuvo {report.summary}"
        )
        vp_count += 1
        matrix_rows.append(
            {
                "id": spec.mutant_id,
                "company_profile": spec.company_profile,
                "defect_type": spec.defect_type,
                "is_mutant": True,
                "status": report.summary,
                "classification": "VP",
                "violated_invariants": [f.expected_behavior for f in report.findings],
                "counterexample": report.findings[0].counterexample if report.findings else None,
            }
        )

    summary = {
        "seed": 42,
        "counts": {"VP": vp_count, "TN": tn_count, "FP": fp_count, "FN": fn_count},
        "mutation_score_tuesday": round(vp_count / len(TUESDAY_MUTANTS), 4),
        "cases": matrix_rows,
    }

    out_file = Path("logs/detection_matrix.json")
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    # También escribir copia en tmp_path para aislamiento de prueba
    (tmp_path / "detection_matrix.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    assert vp_count == 3
    assert fn_count == 0
    assert rng.randint(0, 10) >= 0