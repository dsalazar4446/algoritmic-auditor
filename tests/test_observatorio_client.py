"""Client contract regressions; browser verification covers DOM interactions."""
from html.parser import HTMLParser
from pathlib import Path
import subprocess

HTML = Path(__file__).parents[1] / 'gui/templates/designs/observatorio.html'


class Controls(HTMLParser):
    def __init__(self):
        super().__init__()
        self.controls = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ('input', 'select', 'textarea') and 'id' in attrs:
            self.controls[attrs['id']] = attrs


def test_session_bar_does_not_wrap_workspace():
    text = HTML.read_text()
    session = text.split('<div class="session-bar">', 1)[1].split('<div class="stats">', 1)[0]
    assert session.count('<div') + 1 == session.count('</div>')


def test_form_names_match_streaming_api():
    parser = Controls()
    parser.feed(HTML.read_text())
    expected = {'algorithm': 'target', 'audit-mode': 'audit_mode',
                'description': 'problem_statement', 'code-file': 'code_file',
                'provider': 'provider', 'model': 'model'}
    for control, name in expected.items():
        assert parser.controls[control].get('name') == name


def test_client_correlates_replay_cycles_selection_and_nested_report():
    script = HTML.read_text().split('<script>')[-1].split('</script>')[0]
    script = (HTML.parents[2] / 'static/js/audit_i18n.js').read_text() + '\n' + script[:script.rindex('loadTheme();')]
    checks = r'''
const assert = require('node:assert/strict');
render = () => {}; startTimer = () => {}; stopTimer = () => {}; announce = () => {}; scheduleSnapshot = () => {};
state.runId = 'mine';
const event = (sequence, phase, type='PHASE_TRANSITION', details={}) => ({
  run_id:'mine', session_id:'session', event_id:`e-${sequence}`, sequence,
  timestamp: '2026-12-04T12:00:00Z', phase, event_type:type, details,
  agent_id:'orchestrator', parent_id:'', iteration:1
});
handleEvent({...event(1, 'generation'), run_id:'other'});
assert.equal(state.events.length, 0, 'foreign run ignored');
handleEvent(event(1, 'generation', 'AUDIT_STARTED'));
handleEvent(event(1, 'generation', 'AUDIT_STARTED'));
assert.equal(state.events.length, 1, 'replay deduplicated');
assert.equal(state.currentPhaseIndex, 1, 'lowercase phase accepted');
handleEvent(event(2, 'execution'));
handleEvent(event(3, 'verification'));
handleEvent({...event(4, 'generation'), iteration:2});
assert.equal(state.currentPhaseIndex, 1, 'next GEE cycle moves back to generation');
selectPhase(3);
assert.equal(state.currentPhaseIndex, 1, 'selection does not move execution');
const finding = {classification:'REFUTED', expected_behavior:'x', observed_behavior:'y'};
handleEvent(event(5, 'evidence', 'AUDIT_COMPLETED', {report:{base_report:{findings:[finding]},root_cause_analyses:[]}}));
assert.equal(state.findings.length, 1, 'actual nested findings retained');
assert.equal(state.auditRunning, false);
state.runId='ordered'; state.seen=new Set(); state.cursor=0; state.events=[];
state.auditCompleted=false; state.auditRunning=true;
handleEvent({...event(2,'execution'),run_id:'ordered'});
assert.equal(state.cursor,0,'cursor cannot skip missing events');
assert.equal(state.events.length,0,'future event is buffered');
handleEvent({...event(1,'generation'),run_id:'ordered'});
assert.deepEqual(state.events.map(e=>e.raw.sequence),[1,2], 'HTTP and WS merge in sequence order');
handleEvent({...event(3,'root_cause','AGENT_STARTED'),run_id:'ordered'});
handleEvent({...event(4,'root_cause','ROOT_CAUSE_ANALYSIS_FAILED',{error:'provider unavailable'}),run_id:'ordered'});
handleEvent({...event(5,'evidence'),run_id:'ordered'});
assert.equal(state.completedPhases.has(4), false, 'failed explanation is not complete');
assert.equal(state.failedPhases.has(4), true, 'failed explanation is explicitly unavailable');
handleEvent({...event(7,'evidence','AUDIT_COMPLETED',{report:{base_report:{findings:[]}}}),run_id:'ordered'});
assert.equal(state.auditCompleted,false,'terminal waits for missing event');
handleEvent({...event(6,'evidence'),run_id:'ordered'});
assert.equal(state.auditCompleted,true);
assert.deepEqual(state.events.map(e=>e.raw.sequence),[1,2,3,4,5,6,7]);
state.runId='expired'; state.cursor=0; state.events=[]; state.auditRunning=true; state.auditCompleted=false;
acceptHistory([{...event(10,'execution'),run_id:'expired'}]);
assert.equal(state.auditRunning,true,'diagnostic history gap must not fail server run');
assert.equal(state.auditCompleted,false,'missing history is not a completed audit');
assert.match(state.error,/Historial incompleto/);
state.runId='failure'; state.events=[]; state.cursor=0; state.seen=new Set(); state.pendingEvents=new Map();
state.completedPhases=new Set(); state.failedPhases=new Set(); state.skippedPhases=new Set();
handleEvent({...event(1,'specification','AUDIT_STARTED',{provider:'omniroute',mode:'enhanced'}),run_id:'failure'});
handleEvent({...event(2,'specification','AUDIT_FAILED',{error:'La IA falló: HTTP 401'}),run_id:'failure'});
assert.equal(state.failedPhases.has(0),true,'required specification failure is not complete');
assert.equal(state.auditCompleted,false);
assert.equal(state.auditRunning,false);
assert.equal(state.requestedProvider,'omniroute');
assert.equal(state.aiStatus,'Falló; sin respaldo determinista');
state.runId='ai-success'; state.events=[]; state.cursor=0; state.seen=new Set(); state.pendingEvents=new Map();
handleEvent({...event(1,'generation','HYPOTHESIS_PROPOSED',{source:'llm',executed:false}),run_id:'ai-success'});
assert.match(state.aiStatus,/no ejecutadas ni certificadas/);
handleEvent({...event(2,'evidence','AUDIT_COMPLETED',{report:{base_report:{ai_generation_succeeded:true,ai_proposals:[{status:'INCONCLUSIVE'}],findings:[]}}}),run_id:'ai-success'});
assert.match(state.aiStatus,/1 propuestas IA no ejecutadas/);
global.location={protocol:'http:',host:'localhost'};
global.WebSocket=class {constructor(){throw new Error('WebSocket blocked');}};
assert.doesNotThrow(()=>connectWebSocket(state.runId),'constructor failure still allows HTTP polling');
'''
    result = subprocess.run(['node', '-e', script + checks], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
