"""
Sistema de registro y trazabilidad en JSONL para el Agente Auditor Algorítmico.
Registra cada evento, hipótesis, ejecución y certificado con timestamp, semilla y metadatos.
Extendido con integración al EventBus para distribución en tiempo real.
"""
import os
import json
import time
import subprocess
import asyncio
from datetime import datetime, timezone
from typing import Dict, Any, Optional

# Import event system
from agent.events.schema import RunScopedEvent, EventType, PhaseType, create_run_scoped_event
from agent.events.bus import get_event_bus


class AuditLogger:
    """Registrador estructurado de eventos de auditoría en formato JSONL."""

    def __init__(self, log_dir: str = "logs", log_filename: str = "audit_events.jsonl"):
        self.log_dir = log_dir
        self.log_path = os.path.join(log_dir, log_filename)
        os.makedirs(self.log_dir, exist_ok=True)
        self.git_commit = self._get_git_commit()
        self._event_bus = get_event_bus()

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
        ia_level: str = "VERDE",
        # NEW: run-scoped fields for subagent tracing
        run_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        parent_id: Optional[str] = None,
        phase: Optional[str] = None,
        publish: bool = True,
    ) -> Dict[str, Any]:
        """
        Registra una línea JSONL con esquema estándar de auditoría.
        Si se proporcionan campos run-scoped, también publica al EventBus.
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

        # Add run-scoped fields to JSONL record if provided
        if run_id is not None:
            record["run_id"] = run_id
        if agent_id is not None:
            record["agent_id"] = agent_id
        if parent_id is not None:
            record["parent_id"] = parent_id
        if phase is not None:
            record["phase"] = phase

        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        # Publish to EventBus if run-scoped fields are present
        if publish and run_id is not None and agent_id is not None and parent_id is not None and phase is not None:
            try:
                event = create_run_scoped_event(
                    event_type=EventType(event_type),
                    session_id=session_id,
                    run_id=run_id,
                    agent_id=agent_id,
                    parent_id=parent_id,
                    phase=PhaseType(phase),
                    iteration=iteration,
                    details=details,
                    commit=self.git_commit,
                    seed=seed,
                    ia_level=ia_level,
                )
                # Use asyncio to publish without blocking
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(self._event_bus.publish(event))
                except RuntimeError:
                    # No running loop - run sync
                    asyncio.run(self._event_bus.publish(event))
            except Exception:
                # Silently ignore EventBus errors to not break logging
                pass

        return record
