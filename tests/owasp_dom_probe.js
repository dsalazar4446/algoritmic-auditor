/* Run in the browser preview on a freshly loaded Observatorio page.
 * Uses real event handlers and DOM renderers; no model or audit request.
 * A regression to innerHTML/Markdown must fail the active-node checks.
 */
(() => {
  const attack = '<script>window.__owaspExecuted=true</script>' +
    '<img src="/__owasp_probe" onerror="window.__owaspExecuted=true">' +
    '[enlace](javascript:window.__owaspExecuted=true) ![imagen](/__owasp_probe)';
  const assert = (condition, message) => { if (!condition) throw new Error(message); };
  assert(!state.runId, 'Reload before running this isolated synthetic fixture');
  state.runId = 'synthetic-owasp-dom';
  const event = (sequence, type, phase, details) => ({
    run_id: state.runId, session_id: 'synthetic', event_id: `probe-${sequence}`,
    sequence, event_type: type, phase, details, agent_id: 'synthetic',
    parent_id: '', iteration: 1, timestamp: '2026-12-05T12:00:00Z'
  });
  handleEvent(event(1, 'HYPOTHESIS_PROPOSED', 'generation', {
    message: attack, statement: attack, hypothesis_id: 'synthetic-proposal',
    source: 'llm', executed: false
  }));
  handleEvent(event(2, 'AUDIT_COMPLETED', 'evidence', {report: {
    base_report: {iterations_count: 1, ai_generation_succeeded: true,
      ai_proposals: [{status: 'INCONCLUSIVE', executed: false}],
      findings: [{expected_behavior: attack, observed_behavior: attack, classification: 'INCONCLUSIVE'}]},
    formal_spec: {problem_statement: attack},
    root_cause_analyses: [{root_cause: attack, suggested_fix: attack}]
  }}));
  renderRunSnapshot({schema_version:'2',run_id:state.runId,session_id:'synthetic',options:{output_language:'es',coverage_profile:'standard',seed:42},status:'completed',steps:[],workers:[],partial_evidence:{},report:{...state.report,cases:[],narrative:{status:'available',narrative:{executive_summary:attack}}}});
  state.selectedEventId = 'probe-1';
  render();
  const surfaces = ['logs', 'detail-text', 'current-hypothesis', 'evidence-body', 'evidence-code'];
  for (const id of surfaces) {
    const node = document.getElementById(id);
    const expected = id === 'evidence-code' ? JSON.stringify(attack).slice(1, -1) : attack;
    assert(node.textContent.includes(expected), `${id}: original text must be preserved`);
    assert(!node.querySelector('script,img,iframe,object,embed,a,svg'), `${id}: active payload element`);
  }
  assert(window.__owaspExecuted !== true, 'Payload script executed');
  assert(!performance.getEntriesByType('resource').some(e => e.name.includes('/__owasp_probe')),
    'Payload caused a network request');
  assert(document.getElementById('session-description').textContent.includes('no ejecutadas'),
    'Advisory status missing');
  return {passed: true, surfaces, activePayloadElements: 0, payloadRequests: 0,
    scope: 'Synthetic events through real production renderers; no model resistance measured'};
})()
