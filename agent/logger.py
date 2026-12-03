"""
Sistema de registro y trazabilidad en JSONL para el Agente Auditor Algorítmico.
Registra cada evento, hipótesis, ejecución y certificado con timestamp, semilla y metadatos.
"""
import os
import json
import time
import subprocess
from datetime import datetime, timezone
from typing import Dict, Any, Optional


class AuditLogger:
    """Registrador estructurado de eventos de auditoría en formato JSONL."""

    def __init__(self, log_dir: str = "logs", log_filename: str = "audit_events.jsonl"):
        self.log_dir = log_dir
        self.log_path = os.path.join(log_dir, log_filename)
        os.makedirs(self.log_dir, exist_ok=True)
        self.git_commit = self._get_git_commit()

    def _get_git_commit(self) -> str:
        """Obtiene el hash del commit actual o una marca de entorno reproducible."""
        try:
            res = subprocess.run(
                ["git", "rev-parse", "--short", "HEAD"],
                capture_output=True,
                text=True,
                check=True
            )
            return res.stdout.strip()
        except Exception:
            return "git-commit-initial-rev"

    def log_event(
        self,
        event_type: str,
        session_id: str,
        iteration: int,
        details: Dict[str, Any],
        seed: Optional[int] = 42,
        ia_level: str = "VERDE"
    ) -> Dict[str, Any]:
        """
        Registra una línea JSONL con esquema estándar de auditoría.
        """
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "session_id": session_id,
            "iteration": iteration,
            "commit": self.git_commit,
            "seed": seed,
            "ia_level": ia_level,
            "details": details
        }

        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        return record
