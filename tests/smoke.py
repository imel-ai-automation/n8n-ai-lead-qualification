"""Exercise the actual n8n HTTP entry point with synthetic external services."""
import json
import os
import pathlib
import urllib.error
import urllib.request

base = os.environ.get('PORTFOLIO_URL', 'http://127.0.0.1:15678')
key = os.environ['PORTFOLIO_TEST_KEY']
leads = json.loads((pathlib.Path(__file__).resolve().parents[1] / 'examples/leads.json').read_text())
hot, warm, cold = leads
checks = [
    ('HOT', hot, key, 201, {'category':'HOT','score':100,'notification_status':'sent','follow_up_hours':24}),
    ('WARM / null deadline', warm, key, 201, {'category':'WARM','score':70}),
    ('COLD / mismatch', cold, key, 201, {'category':'COLD','score':80}),
    ('duplicate normalized', {**hot,'email':' DUPLICATE@EXAMPLE.COM '}, key, 409, {'error':'duplicate_email'}),
    ('budget negative', {**hot,'budget':-1}, key, 400, {'error':'invalid_lead'}),
    ('budget string', {**hot,'budget':'5000'}, key, 400, {'error':'invalid_lead'}),
    ('deadline invalid', {**hot,'deadline_days':0}, key, 400, {'error':'invalid_lead'}),
    ('invalid email', {**hot,'email':'not-an-email'}, key, 400, {'error':'invalid_lead'}),
    ('allocation limit', {**hot,'request':'A'*2001}, key, 400, {'error':'invalid_lead'}),
    ('missing key', hot, None, {401,403}, {}),
    ('wrong key', hot, 'incorrect', {401,403}, {}),
]
for prefix, code, expected in [
    ('lookup-fail',503,{'error':'crm_lookup_failed'}),
    ('ai-fail',502,{'error':'qualification_failed'}),
    ('ai-invalid',502,{'error':'qualification_failed'}),
    ('write-fail',502,{'error':'crm_write_unconfirmed'}),
    ('email-fail',202,{'notification_status':'unconfirmed'}),
    ('status-fail',202,{'notification_status':'sent_status_unconfirmed'}),
]:
    checks.append((prefix,{**hot,'email':prefix+'@example.com'},key,code,expected))
for name,payload,api_key,status,expected in checks:
    headers = {'Content-Type':'application/json'}
    if api_key is not None:
        headers['X-API-Key']=api_key
    req = urllib.request.Request(base + '/webhook/ai-lead-qualification',
                                 data=json.dumps(payload).encode(),headers=headers,method='POST')
    try:
        res = urllib.request.urlopen(req,timeout=30)
    except urllib.error.HTTPError as ex:
        res = ex
    with res:
        allowed = {status} if isinstance(status,int) else status
        raw = res.read()
        assert res.status in allowed, (name,res.status,allowed,raw[:300])
        if expected:
            response=json.loads(raw)
            for k,v in expected.items():
                assert response.get(k)==v,(name,k,response.get(k),v)
    print(f'PASS {name} ({res.status})')
print(f'{len(checks)} checks passed')
