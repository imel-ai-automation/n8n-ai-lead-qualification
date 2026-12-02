"""Generate an isolated fixture; replace only external services, not API or scoring."""
import json
import pathlib
import sys

root = pathlib.Path(__file__).resolve().parents[1]
w = json.loads((root / 'workflows/ai-lead-qualification.json').read_text())
w['id'] = 'portfolioSmoke02'
w['settings']['saveDataErrorExecution'] = 'all'
w['settings']['saveDataSuccessExecution'] = 'all'
fixtures = {
    'Look Up Lead': """if ($json.email.startsWith('lookup-fail@')) throw new Error('Mock read failed');
return {json:$json.email.startsWith('duplicate@') ? {email:$json.email} : {}};""",
    'Basic LLM Chain': """if ($json.email.startsWith('ai-fail@')) throw new Error('Mock Ollama unavailable');
if ($json.email.startsWith('ai-invalid@')) return {json:{output:{clarity:'clear', service_fit:'unknown', reason:'Invalid enum'}}};
const service_fit = $json.request.includes('video game') ? 'none' : 'strong';
return {json:{output:{clarity:'clear', service_fit, reason:'Synthetic classification'}}};""",
    'Save Qualified Lead': """if ($json.email.startsWith('write-fail@')) throw new Error('Mock write failed');
if ($json.notification_status !== 'pending') throw new Error('Missing pending status');
return {json:$json};""",
    'Notify Sales Team': """if ($json.email.startsWith('email-fail@')) throw new Error('Mock Gmail unavailable');
return {json:{id:'synthetic-message'}};""",
    'Mark Notification Sent': """if ($('Lead Data').first().json.email.startsWith('status-fail@')) throw new Error('Mock update failed');
return {json:{status:'sent'}};"""
}
remove = {'Ollama Chat Model', 'Structured Output Parser'}
w['nodes'] = [n for n in w['nodes'] if n['name'] not in remove]
for key in remove:
    del w['connections'][key]
for n in w['nodes']:
    name=n['name']
    if name in fixtures:
        n.update(type='n8n-nodes-base.code', typeVersion=2,
                 parameters={'mode':'runOnceForEachItem','jsCode':fixtures[name]})
        n.pop('retryOnFail', None)
    if name == 'Lead Webhook':
        n['credentials']={'httpHeaderAuth':{'id':'portfolioHeader02','name':'Portfolio test only'}}
pathlib.Path(sys.argv[1]).write_text(json.dumps(w))
