"""Exercise catalog UI behavior without network or a browser dependency."""
from pathlib import Path
import subprocess

HTML = Path(__file__).parents[1] / 'gui/templates/designs/observatorio.html'


def test_connection_check_models_failure_and_provider_race():
    script = HTML.read_text().split('<script>')[-1].split('</script>')[0]
    script = (HTML.parents[2] / 'static/js/audit_i18n.js').read_text() + '\n' + script[:script.rindex('loadTheme();')]
    checks = r'''
const assert = require('node:assert/strict');
const controls = new Map();
global.document = {
  getElementById: id => {
    if(!controls.has(id)) controls.set(id, {
      value:'',textContent:'',disabled:false,dataset:{},children:[],
      setAttribute(k,v){this[k]=v}, removeAttribute(k){delete this[k]},
      replaceChildren(){this.children=[]},append(child){this.children.push(child)}
    });
    return controls.get(id);
  },
  createElement: tag => ({tag,textContent:'',value:''})
};
(async()=>{
  $('provider').value='omniroute'; $('model').value='manual-choice';
  let url;
  global.fetch=async requested=>{url=requested;return {ok:true,json:async()=>({
    omniroute:['combo-one','combo-two'],defaults:{omniroute:'combo-one'},
    status:{omniroute:{available:true,message:'catalog'}}
  })}};
  await checkConnection();
  assert.equal(url,'/api/models?provider=omniroute');
  assert.equal($('model').value,'manual-choice','catalog never overwrites user input');
  assert.deepEqual($('model-options').children.map(c=>c.value),['combo-one','combo-two']);
  assert.match($('llm-connection-feedback').textContent,/2/);
  assert.match($('llm-connection-feedback').textContent,/generación no comprobada/i);
  global.fetch=async()=>({ok:true,json:async()=>({omniroute:[],status:{omniroute:{available:false}}})});
  await checkConnection();
  assert.equal($('model-options').children.length,0,'failed check clears old choices');
  assert.equal($('llm-connection-feedback').dataset.status,'error');
  global.fetch=async()=>{throw Error('network')};
  await checkConnection();
  assert.equal($('check-connection').disabled,false);
  assert.equal($('llm-connection-feedback').dataset.status,'error');
  let resolve;
  global.fetch=()=>new Promise(r=>{resolve=r});
  const pending=checkConnection();
  assert.equal($('check-connection').disabled,true);
  $('provider').value='ollama';
  resolve({ok:true,json:async()=>({omniroute:['old'],status:{omniroute:{available:true}}})});
  await pending;
  assert.equal($('model-options').children.length,0,'ignore stale provider response');
})().catch(error=>{console.error(error);process.exitCode=1});
'''
    result = subprocess.run(['node', '-e', script + checks], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
