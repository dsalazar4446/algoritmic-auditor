/* Real browser, production HTML/JS, synthetic network only. No inference. */
const {chromium}=require('playwright');
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
(async()=>{
 const browser=await chromium.launch({headless:true,channel:'chrome'});
 try {
 const page=await browser.newPage();
 const requests=[], errors=[], posts=[]; page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',async route=>{
  const url=new URL(route.request().url()); requests.push(url.pathname);
  if(url.pathname==='/') return route.fulfill({contentType:'text/html',body:fs.readFileSync(path.join(root,'gui/templates/designs/observatorio.html'),'utf8')});
  if(url.pathname.startsWith('/static/')) return route.fulfill({contentType:'text/javascript',body:fs.readFileSync(path.join(root,'gui',url.pathname),'utf8')});
  if(url.pathname.endsWith('/stream')) {posts.push(route.request().postData());return route.fulfill({json:{run_id:'fixture'}});}
  if(url.pathname.endsWith('/events')) return route.fulfill({json:{events:[]}});
  if(url.pathname.endsWith('/report')) return route.fulfill({json:await page.evaluate(()=>window.fixture)});
  return route.abort();
 });
 await page.goto('http://localhost/');
 await page.evaluate(()=>{
  const attack='<img src="/__goldfish_probe" onerror="window.pwned=true"><script>window.pwned=true</script>[link](javascript:alert(1))';
  window.fixture={schema_version:'2',run_id:'fixture',session_id:'session',options:{output_language:'en',coverage_profile:'standard',seed:42},output_language:'en',status:'completed',reason_code:null,warnings:[],
   steps:[{step_id:'server-step',run_id:'fixture',phase:'execution',sequence:1,kind:'deterministic',status:'completed',agent_id:'elephant-fixture',parent_id:null,task_id:null,message:'Executed',input_summary:{},accepted_output:{value:attack},evidence_ids:['case:case-one']},
          {step_id:'worker-step',run_id:'fixture',phase:'generation',sequence:2,kind:'llm',status:'completed',agent_id:'goldfish-one',parent_id:'elephant-fixture',task_id:'task-one',message:'Accepted',accepted_output:[],evidence_ids:[]}],
   workers:[{worker_id:'goldfish-one',step_id:'worker-step',parent_id:'elephant-fixture',task_id:'task-one',task_kind:'generation_initial',status:'completed',requested_provider:'omniroute',requested_model:'synthetic',resolved_model:'synthetic'}],partial_evidence:{},
   report:{base_report:{summary:'Limited deterministic evidence',findings:[],iterations_count:1},coverage_plan:{profile:'standard',seed:42},coverage_result:{status:'partial',outcome:'inconclusive',reason_code:'active_budget',families:[{family_id:'mixed',unique_sequences:1,operations:10,checks:30}]},
    cases:[{definition:{case_id:'case-one',family_id:'mixed',kind:'seeded',seed:42,operations:[{op:'put',args:[attack,1]}]},status:'passed',step_ids:['server-step'],observations:[{oracle_return:null}],checks:[{checker_id:'contents',passed:true}],finding_ids:[]}],reproductions:[],narrative:{status:'available',summary:attack},steps:[],workers:[]}};
 });
 const mode=process.argv[2];
 if(mode==='language'){
  await page.evaluate(async()=>{setLanguage('en'); const data=new FormData();data.set('target','BST');data.set('audit_mode','classic');await startAudit(data);setLanguage('es');});
  assert.match(posts[0],/name="output_language"\r\n\r\nen/);assert.match(posts[0],/name="coverage_profile"\r\n\r\nstandard/);
  assert.equal(await page.evaluate(()=>state.runLanguage),'en');
  assert.equal(await page.evaluate(()=>state.snapshot.options.output_language),'en');
  assert.equal(await page.evaluate(()=>localStorage.getItem('audit-language')),'es');
  assert.match(await page.locator('#status').innerText(),/Completed|completed/);
 } else if(mode==='stale'){
  await page.evaluate(async()=>{state.runId='fixture'; let release; const original=fetch; window.fetch=()=>new Promise(resolve=>release=()=>resolve({ok:true,json:async()=>window.fixture})); const pending=fetchRunSnapshot('fixture');state.runId='new-run';release();await pending;window.fetch=original;});
  assert.equal(await page.evaluate(()=>state.snapshot),null);
 } else {
  await page.evaluate(()=>{state.runId='fixture';state.runLanguage='en';renderRunSnapshot(window.fixture);selectPhase(2);});
  if(mode==='canonical'){
   await page.evaluate(()=>applyEvent({run_id:'fixture',session_id:'session',event_id:'late',sequence:99,phase:'evidence',event_type:'AUDIT_FAILED',agent_id:'diag',timestamp:new Date().toISOString(),details:{error:'stale failure'}}));
   assert.equal(await page.evaluate(()=>state.auditCompleted),true);
   assert.equal(await page.evaluate(()=>state.report===state.snapshot.report),true);
  }
  if(mode==='copy'){
   assert.match(await page.locator('#logs').innerText(),/No events yet/);
   assert.match(await page.locator('#delegation-tree').innerText(),/Completed/);
   await page.evaluate(()=>{window.fixture.report.coverage_result.reason_code='budget_exhausted';renderRunSnapshot(window.fixture);});
   assert.match(await page.locator('#coverage-summary').innerText(),/Active budget exhausted/);
  }
  if(mode==='references'){
   await page.evaluate(()=>{window.fixture.steps[0].evidence_ids=['cert-one'];window.fixture.report.cases[0].checks[0].certificate_id='cert-one';renderRunSnapshot(window.fixture);});
  }
  const step=page.locator('[data-step-id="server-step"]');
  assert.equal(await step.count(),1,'server step must be selectable');
  await step.click();
  if(mode==='references'){const data=JSON.parse(await page.locator('#step-dialog-content').innerText());assert.equal(data.references[0].certificate.checker_id,'contents');}
  if(mode==='identity'){
   assert.equal(await page.locator('dialog').getAttribute('aria-labelledby'),'step-dialog-title');
   assert.equal(await page.locator('dialog').evaluate(n=>n.open),true);
   assert.match(await page.locator('#step-dialog-content').innerText(),/oracle_return/);
   assert.match(await page.locator('#evidence-code').innerText(),/server-step/);
   await page.keyboard.press('Escape');await page.evaluate(()=>selectPhase(1));await page.locator('[data-step-id="worker-step"]').click();
   assert.match(await page.locator('#step-dialog-content').innerText(),/resolved_model/);
   assert.match(await page.locator('#delegation-tree').innerText(),/goldfish-one/);
  }
  if(mode==='focus'){
   await page.locator('#step-dialog-close').focus();
   await page.evaluate(()=>{const next=structuredClone(window.fixture);next.steps[0].accepted_output={updated:1};renderRunSnapshot(next);});
   assert.equal(await page.evaluate(()=>document.activeElement.id),'step-dialog-close');
   assert.equal(await page.evaluate(()=>state.selectedStepId),'server-step');
   await page.keyboard.press('Escape');
   assert.equal(await page.evaluate(()=>document.activeElement.dataset.stepId),'server-step');
   assert(!requests.some(p=>p.endsWith('/cancel')));
  }
  if(mode==='hostile'){
   assert.equal(await page.locator('#step-dialog-content script,#step-dialog-content img,#evidence-code img,#narrative-content a,#narrative-content img').count(),0);
   assert.match(await page.locator('#narrative-content').innerText(),/__goldfish_probe/);
   assert.equal(await page.evaluate(()=>window.pwned),undefined);
   assert(!requests.some(p=>p.includes('__goldfish_probe')));
  }
  if(mode==='download'){
   await page.keyboard.press('Escape');
   const download=page.waitForEvent('download');await page.evaluate(()=>downloadEvidence());
   const file=await download; const data=JSON.parse(fs.readFileSync(await file.path(),'utf8'));
   assert.equal(data.steps[0].step_id,'server-step');assert.equal(data.report.cases[0].definition.case_id,'case-one');
   assert.deepEqual(data,await page.evaluate(()=>window.fixture));
   await page.evaluate(()=>{const partial=structuredClone(window.fixture);partial.report=null;partial.status='failed';partial.partial_evidence={cases:window.fixture.report.cases};renderRunSnapshot(partial);});
   assert.equal(await page.locator('#download').isEnabled(),true);
  }
 }
 assert.deepEqual(errors,[]);
 console.log(mode+': passed');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
