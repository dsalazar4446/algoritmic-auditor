"""Fresh-state lockstep execution, never execution of model-authored programs."""
import time
from agent.coverage.adapters import ImplementationAdapter, observe_witness
from agent.schemas.coverage import CaseDefinition, CaseExecutionRecord, OperationObservation, CaseCheck
from agent.coverage.seeds import fingerprint


def execute_case(case: CaseDefinition, adapter: ImplementationAdapter) -> CaseExecutionRecord:
    started = time.monotonic()
    record = CaseExecutionRecord(definition=case, status='passed')
    location = 'target'

    def check(checker, passed, index, descriptions=None):
        record.checks.append(CaseCheck(checker_id=checker, operation_index=index, passed=passed,
            violation_type=None if passed else checker + '_mismatch', original_description=descriptions or [],
            certificate_id='cert-' + fingerprint([case.case_id, checker, index])[:24]))

    try:
        target = adapter.new_target()
        location = 'oracle'
        oracle = adapter.new_oracle()
        for index, operation in enumerate(case.operations):
            location = 'witness'
            if index == case.witness.get('before_index'):
                record.witness_observed = observe_witness(adapter, target, case.witness)
            values, exceptions = [], []
            for side, apply, instance in [('target', adapter.apply_target, target), ('oracle', adapter.apply_oracle, oracle)]:
                location = side
                try:
                    values.append(apply(instance, operation))
                    exceptions.append(None)
                except KeyError:
                    values.append(None)
                    exceptions.append('KeyError')
            location = 'snapshot'
            state = adapter.snapshot(target)
            observation = OperationObservation(operation_index=index, target_return=values[0], oracle_return=values[1],
                target_exception=exceptions[0], oracle_exception=exceptions[1], state=state,
                oracle_state={'items': [[k, v] for k, v in oracle.items()], 'size': len(oracle)},
                checker_ids=['observable_return', 'content', 'size', 'invariants'])
            record.observations.append(observation)
            # A technical validator error must not convert a return mismatch to certification.
            location = 'validator'
            validation = adapter.validate(target)
            check('observable_return', exceptions[0] == exceptions[1] and values[0] == values[1], index)
            check('content', dict(state['items']) == oracle and len(state['items']) == len(oracle), index)
            check('size', state['size'] == len(oracle), index)
            check('invariants', validation['is_valid'], index, validation['violations'])
            if any(not c.passed for c in record.checks):
                record.status = 'violation'
                record.first_failed_index = index
                break
        if record.status == 'passed':
            location = 'witness'
            if case.witness.get('before_index') == len(case.operations):
                record.witness_observed = observe_witness(adapter, target, case.witness)
            location = 'validator'
            validation = adapter.validate(target)
            check('invariants', validation['is_valid'], None, validation['violations'])
            if not validation['is_valid']:
                record.status = 'violation'
                record.first_failed_index = len(case.operations)
            elif not record.witness_observed:
                record.status, record.reason_code = 'unsupported', 'required_witness_not_observed'
    except Exception:
        record.status, record.reason_code = 'error', location + '_error'
        # No exception text/raw payload or fabricated refutation.
    finally:
        record.duration_seconds = time.monotonic() - started
    return record
