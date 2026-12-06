"""Each legacy proposal must distinguish catalog success from failed upstreams."""
from pathlib import Path
import subprocess
import pytest

ROOT = Path(__file__).parents[1] / 'gui/templates/designs'


@pytest.mark.parametrize('name', ['proposal_1_interstellar_dark', 'proposal_2_comando_estelar', 'proposal_3_laboratorio'])
def test_proposal_catalog_states_and_url_validation(name):
    script = (ROOT / (name + '.html')).read_text().split('<script>')[-1].split('</script>')[0]
    script = script[:script.rindex("$('#api-base').value=apiBase;")]
    setup = r'''
const assert=require('node:assert/strict');
const controls=new Map();
global.document={querySelector:s=>{
  if(!controls.has(s)) controls.set(s,{value:'',textContent:'',disabled:false,dataset:{},
    setAttribute(k,v){this[k]=v},removeAttribute(k){delete this[k]},
    replaceChildren(){},append(){}});
  return controls.get(s);
},querySelectorAll:()=>[]};
global.window={addEventListener(){}};
global.location={protocol:'http:',origin:'http://localhost:8002'};
global.localStorage={getItem(){return null}};
'''
    checks = r'''
(async()=>{
  $('#api-base').value='not a url';
  await checkModels();
  assert.equal(feedback.key,'invalidUrl');
  assert.equal($('#api-base')['aria-invalid'],'true');
  $('#api-base').value='http://localhost:8002'; $('#provider').value='omniroute';
  global.fetch=async()=>({ok:true,json:async()=>({omniroute:[],status:{omniroute:{available:false}}})});
  await checkModels();
  assert.equal(feedback.key,'catalogUnavailable','HTTP 200 is not upstream success');
  assert.equal($('#connection-feedback').dataset.status,'error');
  global.fetch=async()=>({ok:true,json:async()=>({omniroute:['one'],status:{omniroute:{available:true}}})});
  await checkModels();
  assert.equal(feedback.key,'modelsOk');
  assert.equal($('#connection-feedback').dataset.status,'success');
  assert.equal($('#api-base')['aria-invalid'],undefined);
  assert.equal($('#check-models').disabled,false);
})().catch(error=>{console.error(error);process.exitCode=1});
'''
    result = subprocess.run(['node', '-e', setup + script + checks], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
