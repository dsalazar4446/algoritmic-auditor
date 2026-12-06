"""Active-time campaign. Synchronous operations are measured, not preempted."""
import asyncio
import time
from contextlib import contextmanager
from agent.coverage.catalog import directed_cases, candidate
from agent.coverage.adapters import UnsupportedCoverage
from agent.coverage.execution import execute_case
from agent.schemas.coverage import CoverageResult, FamilyResult, ReproductionRecord, CaseExecutionRecord


class ActiveBudget:
    def __init__(self, limit_seconds=30.0, clock=time.monotonic):
        self.limit_seconds, self.clock = limit_seconds, clock
        self._elapsed = 0.0
        self._started = None

    @property
    def elapsed(self):
        return self._elapsed + (self.clock() - self._started if self._started is not None else 0)

    @property
    def exhausted(self): return self.elapsed >= self.limit_seconds

    @contextmanager
    def segment(self):
        outer = self._started is None
        if outer: self._started = self.clock()
        try: yield
        finally:
            if outer:
                self._elapsed += self.clock() - self._started
                self._started = None


class CoverageCampaign:
    def __init__(self, plan, adapter, *, budget, record_case):
        self.plan, self.adapter, self.budget, self.record_case = plan, adapter, budget, record_case
        self.families = {f.family_id: FamilyResult(family_id=f.family_id, directed_planned=len(f.directed_case_ids), pending=len(f.directed_case_ids)+f.unique_quota) for f in plan.families}
        self.seen = set()
        self.finding = None
        self.reproductions = []
        self.stopped = None

    def result(self, reason=None):
        complete = all(f.directed_completed == f.directed_planned and f.unique_sequences >= self.plan.unique_quota for f in self.families.values())
        return CoverageResult(status='complete' if complete else 'partial',
            outcome='violation_found' if self.finding else 'no_violation_observed' if complete else 'inconclusive',
            reason_code=reason, families=list(self.families.values()), active_seconds=self.budget.elapsed,
            overrun_seconds=max(0, self.budget.elapsed-self.budget.limit_seconds), reproductions=self.reproductions)

    async def _execute(self, case, *, replay=False):
        family = self.families[case.family_id]
        with self.budget.segment():
            try:
                record = execute_case(case, self.adapter)
            except Exception:
                record = CaseExecutionRecord(definition=case, status='error', reason_code='infrastructure_error')
            if not replay:
                family.operations += len(record.observations)
                family.checks += len(record.checks)
                if record.status == 'passed' and record.witness_observed and record.checks and all(c.passed for c in record.checks):
                    if case.kind == 'directed': family.directed_completed += 1
                    else: family.unique_sequences += 1
                    family.pending = family.directed_planned-family.directed_completed + self.plan.unique_quota-family.unique_sequences
                elif record.status == 'violation':
                    self.finding = record
                else:
                    family.errors += 1
                    family.reason_code = record.reason_code or 'incomplete_case'
                    if record.status == 'error' and not record.recoverable:
                        self.stopped = record.reason_code or 'infrastructure_error'
            # Recording deterministic evidence belongs to the active budget too.
            await self.record_case(record)
        await asyncio.sleep(0)  # cancellation boundary before any replay/refinement
        return record

    async def _replay(self):
        original = self.finding
        failed = next(c for c in original.checks if not c.passed)
        reproduction = ReproductionRecord(original_case_id=original.definition.case_id, status='not_attempted',
            reason_code='budget_exhausted', checker_id=failed.checker_id,
            violation_type=failed.violation_type, operation_index=failed.operation_index)
        if not self.budget.exhausted:
            replay = original.definition.model_copy(deep=True, update={'case_id': original.definition.case_id+'.replay'})
            record = await self._execute(replay, replay=True)
            reproduced = any(not c.passed and (c.checker_id, c.violation_type, c.operation_index) == (failed.checker_id, failed.violation_type, failed.operation_index) for c in record.checks)
            reproduction.replay_case_id = replay.case_id
            reproduction.status = 'reproduced' if reproduced else 'not_reproduced'
            reproduction.reason_code = record.reason_code
        self.reproductions.append(reproduction)

    async def run(self, after_directed=None):
        if not self.adapter.capabilities.get('content_oracle'):
            return self.result('unsupported_capability')
        if self.budget.exhausted: return self.result('budget_exhausted')
        with self.budget.segment():
            try: directed = directed_cases(self.plan, self.adapter)
            except UnsupportedCoverage: return self.result('unsupported_precondition')
        for case in directed:
            if self.budget.exhausted: return self.result('budget_exhausted')
            await self._execute(case)
            if self.finding:
                await self._replay()
                return self.result('budget_exhausted' if self.budget.exhausted else 'violation_found')
            if self.stopped: return self.result(self.stopped)
        if self.budget.exhausted: return self.result('budget_exhausted')
        if after_directed is not None:
            await after_directed(self.result())  # LLM/network wait explicitly outside active segments
        for family_plan in self.plan.families:
            family = self.families[family_plan.family_id]
            for index in range(family_plan.candidate_limit):
                if family.unique_sequences >= family_plan.unique_quota: break
                if self.budget.exhausted: return self.result('budget_exhausted')
                with self.budget.segment():
                    family.candidates += 1
                    try: case = candidate(self.plan, self.adapter, family.family_id, index)
                    except UnsupportedCoverage:
                        family.reason_code = 'unsupported_precondition'
                        break
                    duplicate = case.fingerprint in self.seen
                    if duplicate: family.duplicates += 1
                    else: self.seen.add(case.fingerprint)
                if duplicate:
                    await asyncio.sleep(0)
                    continue
                if self.budget.exhausted: return self.result('budget_exhausted')
                await self._execute(case)
                if self.finding:
                    await self._replay()
                    return self.result('budget_exhausted' if self.budget.exhausted else 'violation_found')
                if self.stopped: return self.result(self.stopped)
        result = self.result()
        result.reason_code = 'coverage_complete' if result.status == 'complete' else 'candidates_exhausted'
        return result
