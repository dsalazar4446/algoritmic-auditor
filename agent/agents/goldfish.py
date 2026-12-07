"""One-use LLM task executor. No tools, persistent conversation or process."""
import asyncio
import time
from datetime import datetime, timezone
from typing import Awaitable, Callable, TypeVar
from pydantic import ConfigDict, Field, JsonValue
from agent.events.schema import PhaseType, EventType, create_run_scoped_event
from agent.i18n import message
from agent.llm.config import LLMConfig
from agent.llm.providers import LLMProvider
from agent.runs.registry import RunRegistry
from agent.schemas.run_types import HostRecord, GoldfishTaskKind, OutputLanguage, AuditStepRecord, WorkerRecord

T = TypeVar('T')


class GoldfishTask(HostRecord):
    model_config = ConfigDict(frozen=True, extra='forbid')
    task_id: str
    worker_id: str
    run_id: str
    session_id: str
    parent_id: str
    task_kind: GoldfishTaskKind
    phase: PhaseType
    iteration: int = 0
    output_language: OutputLanguage = 'es'
    input_summary: dict[str, JsonValue] = Field(default_factory=dict)


class GoldfishWorker:
    def __init__(self, task: GoldfishTask, config: LLMConfig, registry: RunRegistry, provider_factory: Callable[[], LLMProvider]):
        self.task = task
        self.config = config
        self.registry = registry
        self.provider_factory = provider_factory
        self._used = False

    async def run(self, operation: Callable[[LLMProvider], Awaitable[T]], validate: Callable[[T], T]) -> T:
        if self._used:
            raise RuntimeError('Goldfish workers are single-use')
        self._used = True
        task = self.task
        snapshot = self.registry.get(task.run_id)
        if snapshot is None or snapshot.session_id != task.session_id or task.parent_id != 'elephant-' + task.run_id:
            raise ValueError('Invalid delegation identity')
        if snapshot.options.output_language != task.output_language:
            raise ValueError('Delegation language mismatch')
        if any(w.status == 'running' for w in snapshot.workers):
            raise ValueError('An LLM worker is already active')
        started = time.monotonic()
        step = AuditStepRecord(step_id=task.task_id, run_id=task.run_id, phase=task.phase,
            sequence=len(snapshot.steps)+1, iteration=task.iteration, agent_id=task.worker_id,
            parent_id=task.parent_id, task_id=task.task_id, kind='llm', status='pending',
            message_code='worker.delegated', message=message('worker.delegated',task.output_language),
            input_summary=task.input_summary)
        model_stage = {'specification':'problem_engine','generation_initial':'hybrid_generator','generation_refinement':'hybrid_generator','root_cause':'root_cause','audit_report':'audit_report'}[task.task_kind]
        worker = WorkerRecord(worker_id=task.worker_id, task_id=task.task_id, task_kind=task.task_kind,
            parent_id=task.parent_id, step_id=step.step_id, requested_provider=self.config.provider.value,
            requested_model=self.config.get_task_model_override(model_stage))
        def event(kind):
            return create_run_scoped_event(kind, task.session_id, task.run_id, task.worker_id, task.parent_id, task.phase, task.iteration, details={'task_kind':task.task_kind})
        provider = None
        failure = None
        result = None
        cancelled = False
        try:
            await self.registry.publish_step(step, event(EventType.TASK_DELEGATED))
            step.status = worker.status = 'running'
            step.started_at = worker.started_at = datetime.now(timezone.utc)
            step.message_code = 'status.running'
            step.message = message(step.message_code, task.output_language)
            self.registry.set_worker(task.run_id, worker)
            await self.registry.publish_step(step, event(EventType.AGENT_STARTED))
            provider = self.provider_factory()
            async def execute():
                return validate(await operation(provider))
            retries = self.config.max_retries
            timeout = self.config.timeout_seconds*(retries+1)+retries*(retries+1)/2
            result = await asyncio.wait_for(execute(), timeout=timeout)
        except asyncio.CancelledError as error:
            failure, cancelled = error, True
        except BaseException as error:
            failure = error
        finally:
            if provider is not None:
                async def cleanup():
                    await asyncio.wait_for(provider.close(), self.config.timeout_seconds)
                closing = asyncio.create_task(cleanup())
                while not closing.done():
                    try:
                        await asyncio.shield(closing)
                    except asyncio.CancelledError as error:
                        cancelled = True
                        if failure is None:
                            failure = error
                    except Exception:
                        break
                try:
                    closing.result()
                except BaseException:
                    step.cleanup_warnings.append('provider_cleanup_failed')
            status = 'cancelled' if cancelled else 'failed' if failure is not None else 'completed'
            step.status = worker.status = status
            step.finished_at = worker.finished_at = datetime.now(timezone.utc)
            step.duration_seconds = time.monotonic()-started
            step.message_code = 'status.'+status
            step.message = message(step.message_code, task.output_language)
            if failure is not None:
                step.reason_code = 'cancelled' if cancelled else 'timeout' if isinstance(failure, TimeoutError) else 'task_failed'
            if status == 'completed':
                def serialize(value):
                    if hasattr(value, 'model_dump'):
                        return value.model_dump(mode='json')
                    if isinstance(value, list):
                        return [serialize(item) for item in value]
                    return value
                step.accepted_output = serialize(result)
                step.evidence_ids = ['run:' + task.run_id]
            self.registry.set_worker(task.run_id, worker)
            terminal = {'completed':EventType.AGENT_COMPLETED,'failed':EventType.AGENT_FAILED,'cancelled':EventType.AGENT_CANCELLED}[status]
            await self.registry.publish_step(step, event(terminal))
            self.task = None
            self.provider_factory = None
            provider = operation = validate = None
        if failure is not None:
            raise failure
        return result
