"""Audit services and lifecycle of background streaming runs."""
import asyncio
import json
import secrets
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from audit_runner import run_full_audit
from agent.events.bus import get_event_bus
from agent.runs.registry import RunRegistry
from agent.schemas.run_types import AuditRunOptions


def llm_config(provider, model):
    from agent.llm.config import LLMConfig, ProviderType
    from agent.llm.safety import validate_inputs
    validate_inputs(model=model)
    return LLMConfig(provider=ProviderType(provider), enable_fallback=False,
        problem_engine_model=model, hybrid_generator_model=model,
        root_cause_model=model, audit_report_model=model)


class AuditService:
    _tasks = {}
    _finalizers = {}
    _registry = None

    @classmethod
    def registry(cls):
        bus = get_event_bus()
        if cls._registry is None or cls._registry.bus is not bus:
            cls._registry = RunRegistry(bus)
        return cls._registry

    @staticmethod
    async def run_audit(target: str) -> Dict[str, Any]:
        target_filter = "hash" if target.lower() == "hash_table" else target.lower()
        result = await asyncio.to_thread(run_full_audit, target_filter)
        if result.get("reports"):
            return {"summary": result["reports"][0].get("summary", "Sin resumen"),
                    "detection_matrix": result.get("matrix", {})}
        return {"summary": "No results", "detection_matrix": {}}

    @staticmethod
    async def run_enhanced_audit(target: str, problem_statement=None, code_path=None,
                                 provider="auto", model=None, output_language='es',
                                 coverage_profile='standard', seed=None, audit_mode='enhanced') -> Dict[str, Any]:
        run = await AuditService.run_enhanced_audit_streaming(target, problem_statement,
            code_path, provider, model, audit_mode=audit_mode, output_language=output_language,
            coverage_profile=coverage_profile, seed=seed)
        try:
            await AuditService.wait_finished(run)
        except asyncio.CancelledError:
            AuditService.cancel(run)
            raise
        snapshot = AuditService.registry().get(run)
        if snapshot.status != 'completed' or snapshot.report is None:
            raise RuntimeError('Audit failed')
        return snapshot.report.model_dump(mode='json')

    @staticmethod
    async def run_enhanced_audit_streaming(
        target: str, problem_statement: Optional[str] = None, code_path: Optional[str] = None,
        provider: str = "auto", model: Optional[str] = None,
        session_id: Optional[str] = None, run_id: Optional[str] = None,
        audit_mode: str = "enhanced", cleanup_code: bool = False,
        output_language='es', coverage_profile='standard', seed=None,
    ) -> str:
        from agent.llm.safety import validate_inputs, read_code
        from agent.schemas.formal_spec import AlgorithmTarget
        from agent.events.schema import create_run_scoped_event, EventType, PhaseType
        from agent.i18n import message
        from audit_runner_enhanced import run_enhanced_audit

        options = AuditRunOptions(output_language=output_language, coverage_profile=coverage_profile, seed=seed)
        validate_inputs(problem_statement, model)
        if audit_mode not in ('classic', 'enhanced'):
            raise ValueError('Invalid audit mode')
        target_enum = AlgorithmTarget(target.upper())
        config = llm_config(provider, model)
        if code_path:
            read_code(code_path)
        if options.seed is None:
            options = options.model_copy(update={'seed': secrets.randbits(64)})
        session_id = session_id or uuid.uuid4().hex
        run_id = run_id or str(uuid.uuid4())
        registry = AuditService.registry()
        registry.reserve(run_id, session_id, options)
        finalized = False
        data = None
        status, reason, error = 'cancelled', 'cancelled', None
        phase = PhaseType.SPECIFICATION

        async def publish(kind, phase, details):
            await registry.bus.publish(create_run_scoped_event(kind, session_id, run_id,
                'elephant-'+run_id, run_id, phase, details=details))

        async def finalize():
            nonlocal finalized
            if finalized:
                return
            finalized = True
            try:
                registry.finish(run_id, status, reason)
                details = {'reason_code': reason, 'message': message('status.'+status, output_language)}
                if status == 'completed':
                    details['report'] = data
                else:
                    details['error'] = error or message('reason.cancelled', output_language)
                await publish(EventType.AUDIT_COMPLETED if status == 'completed' else EventType.AUDIT_FAILED,
                              phase, details)
            finally:
                if cleanup_code and code_path:
                    Path(code_path).unlink(missing_ok=True)
                AuditService._tasks.pop(run_id, None)

        async def background():
            nonlocal data, status, reason, error, phase
            try:
                # A cancellation before this coroutine starts is handled by done().
                await publish(EventType.AUDIT_STARTED, PhaseType.SPECIFICATION,
                    {'target': target, 'mode': audit_mode, 'provider': provider,
                     'message': message('status.running', output_language)})
                await asyncio.sleep(0)
                report = await run_enhanced_audit(target=target_enum,
                    problem_statement=problem_statement, code_path=code_path, llm_config=config,
                    verbose=False, enable_hybrid=audit_mode == 'enhanced',
                    session_id=session_id, run_id=run_id, run_registry=registry,
                    **options.model_dump())
                data = report.model_dump(mode='json') if hasattr(report, 'model_dump') else report
                status, reason, phase = 'completed', None, PhaseType.EVIDENCE
            except asyncio.CancelledError:
                status, reason = 'cancelled', 'cancelled'
                raise
            except Exception as exc:
                from agent.llm.errors import public_error
                status, reason, error = 'failed', 'required_stage_failed', public_error(exc)
                history = registry.bus.history(run_id)
                phase = history[-1].phase if history else PhaseType.SPECIFICATION
            finally:
                closing = asyncio.create_task(finalize())
                AuditService._finalizers[run_id] = closing
                while not closing.done():
                    try:
                        await asyncio.shield(closing)
                    except asyncio.CancelledError:
                        continue
                closing.result()

        def done(task):
            if not finalized:
                AuditService._finalizers[run_id] = asyncio.create_task(finalize())
            # Retrieve unexpected task exceptions without exposing private errors.
            if not task.cancelled():
                task.exception()

        task = asyncio.create_task(background())
        AuditService._tasks[run_id] = task
        task.add_done_callback(done)
        return run_id

    @staticmethod
    async def wait_finished(run_id):
        """Await background execution and finalization (also used by synchronous API)."""
        task = AuditService._tasks.get(run_id)
        if task is not None:
            await asyncio.shield(asyncio.gather(task, return_exceptions=True))
        closing = AuditService._finalizers.pop(run_id, None)
        if closing is not None:
            await asyncio.shield(closing)

    @staticmethod
    def cancel(run_id):
        task = AuditService._tasks.get(run_id)
        if task is None or task.done():
            return False
        task.cancel()
        return True

    @staticmethod
    def get_last_logs():
        log_path = Path(__file__).parent / '../../logs/audit_events.jsonl'
        if not log_path.exists():
            return []
        return [json.loads(line) for line in log_path.read_text().splitlines()]
