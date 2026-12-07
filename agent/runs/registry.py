"""Authoritative run evidence, retained independently of event delivery."""
from collections import OrderedDict
from agent.events.bus import EventBus
from agent.events.schema import RunScopedEvent
from agent.schemas.audit_run import AuditRunOptions, AuditRunSnapshot, AuditStepRecord, WorkerRecord
from agent.schemas.audit_report import EnhancedAuditReport

_TERMINAL = {'completed', 'failed', 'cancelled'}


class RunCapacityError(RuntimeError):
    """No completed run can be evicted to admit another run."""


class RunRegistry:
    def __init__(self, bus: EventBus, capacity: int = 100):
        if capacity < 1:
            raise ValueError('Capacity must be positive')
        self.bus = bus
        self.capacity = capacity
        self._runs: OrderedDict[str, AuditRunSnapshot] = OrderedDict()

    def reserve(self, run_id: str, session_id: str, options: AuditRunOptions) -> None:
        if run_id in self._runs:
            raise ValueError('Run ID already retained')
        if len(self._runs) >= self.capacity:
            victim = next((key for key, value in self._runs.items() if value.status in _TERMINAL), None)
            if victim is None:
                raise RunCapacityError('All retained runs are active')
            del self._runs[victim]
            self.bus.forget_run(victim)
        self._runs[run_id] = AuditRunSnapshot(run_id=run_id, session_id=session_id, options=options, output_language=options.output_language)
        self.bus.retain_run(run_id)

    def get(self, run_id: str) -> AuditRunSnapshot | None:
        record = self._runs.get(run_id)
        if record is None:
            return None
        if record.status in _TERMINAL:
            self._runs.move_to_end(run_id)
        return record.model_copy(deep=True)

    def _active(self, run_id: str) -> AuditRunSnapshot:
        record = self._runs[run_id]
        if record.status in _TERMINAL:
            raise ValueError('Run is terminal')
        return record

    async def publish_step(self, step: AuditStepRecord, event: RunScopedEvent) -> None:
        record = self._active(step.run_id)
        if event.run_id != step.run_id or event.session_id != record.session_id:
            raise ValueError('Step/event identity mismatch')
        if event.agent_id != step.agent_id or event.parent_id != step.parent_id:
            raise ValueError('Step/event agent mismatch')
        existing = next((i for i, old in enumerate(record.steps) if old.step_id == step.step_id), None)
        if existing is not None:
            old = record.steps[existing]
            if old.status in _TERMINAL or old.status == 'skipped':
                raise ValueError('Step is already terminal')
            if (old.agent_id, old.task_id, old.sequence) != (step.agent_id, step.task_id, step.sequence):
                raise ValueError('Step identity changed')
            record.steps[existing] = step.model_copy(deep=True)
        else:
            if any(old.sequence == step.sequence for old in record.steps):
                raise ValueError('Duplicate step sequence')
            record.steps.append(step.model_copy(deep=True))
        record.status = 'running'
        event.details = {**event.details, 'step_id': step.step_id}
        await self.bus.publish(event)

    def set_worker(self, run_id: str, worker: WorkerRecord) -> None:
        record = self._active(run_id)
        existing = next((i for i, old in enumerate(record.workers) if old.worker_id == worker.worker_id), None)
        if existing is None:
            record.workers.append(worker.model_copy(deep=True))
        else:
            if record.workers[existing].status in _TERMINAL:
                raise ValueError('Worker already terminal')
            record.workers[existing] = worker.model_copy(deep=True)

    def set_partial(self, run_id: str, key: str, value) -> None:
        from copy import deepcopy
        self._active(run_id).partial_evidence[key] = deepcopy(value)

    def append_partial(self, run_id: str, key: str, value) -> None:
        from copy import deepcopy
        self._active(run_id).partial_evidence.setdefault(key, []).append(deepcopy(value))

    def set_report(self, run_id: str, report: EnhancedAuditReport) -> None:
        record = self._active(run_id)
        if report.run_id != run_id or report.base_report.session_id != record.session_id:
            raise ValueError('Report identity mismatch')
        record.report = report.model_copy(deep=True)

    def finish(self, run_id: str, status: str, reason_code: str | None) -> None:
        if status not in _TERMINAL:
            raise ValueError('Invalid terminal status')
        record = self._runs[run_id]
        if record.status in _TERMINAL:
            return
        if any(worker.status == 'running' for worker in record.workers):
            raise ValueError('Cannot finish with running workers')
        record.status = status
        record.reason_code = reason_code
        if record.report is not None:
            record.report.status = status
            record.report.reason_code = reason_code
            record.report.steps = [step.model_copy(deep=True) for step in record.steps]
            record.report.workers = [worker.model_copy(deep=True) for worker in record.workers]
        self._runs.move_to_end(run_id)
        # Keep retention ownership until coordinated eviction, not just finish.
