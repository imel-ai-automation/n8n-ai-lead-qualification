#!/usr/bin/env bash
# Requires the n8n image already present locally. No live credentials or external services.
set -euo pipefail
cd "$(dirname "$0")/.."
image="${N8N_TEST_IMAGE:-n8nio/n8n:2.49.9}"
dir="$(mktemp -d)"
container="lead-qualification-smoke-$$"
cleanup() { docker rm -f "$container" >/dev/null 2>&1 || true; rm -rf "$dir"; }
trap cleanup EXIT
python3 tests/build-fixture.py "$dir/fixture.json"
export PORTFOLIO_TEST_KEY="$(openssl rand -hex 32)"
docker run --pull=never -d --rm --name "$container" -p 127.0.0.1::5678 \
  -e N8N_DIAGNOSTICS_ENABLED=false -e N8N_VERSION_NOTIFICATIONS_ENABLED=false \
  -e N8N_TEMPLATES_ENABLED=false --entrypoint sh "$image" -c 'sleep 600' >/dev/null
docker cp "$dir/fixture.json" "$container:/tmp/portfolio-workflow.json"
docker exec -e PORTFOLIO_TEST_KEY "$container" node -e 'require("fs").writeFileSync("/tmp/portfolio-credential.json",JSON.stringify([{id:"portfolioHeader02",name:"Portfolio test only",type:"httpHeaderAuth",data:{name:"X-API-Key",value:process.env.PORTFOLIO_TEST_KEY}}]),{mode:0o600})'
docker exec "$container" n8n import:credentials --input=/tmp/portfolio-credential.json >"$dir/import.log" 2>&1 || { tail -30 "$dir/import.log"; exit 1; }
docker exec "$container" rm /tmp/portfolio-credential.json
docker exec "$container" n8n import:workflow --input=/tmp/portfolio-workflow.json
docker exec "$container" n8n publish:workflow --id=portfolioSmoke02
docker exec -d "$container" sh -c 'n8n start >/tmp/portfolio-n8n.log 2>&1'
port="$(docker port "$container" 5678/tcp | awk -F: '$1=="127.0.0.1"{print $2; exit}')"
test -n "$port"
export PORTFOLIO_URL="http://127.0.0.1:$port"
for i in $(seq 1 60); do
  status="$(curl -s -m 2 -o /dev/null -w "%{http_code}" -X POST "$PORTFOLIO_URL/webhook/ai-lead-qualification" || true)"
  if [[ "$status" == 401 || "$status" == 403 ]]; then
    python3 tests/smoke.py || { docker exec "$container" tail -35 /tmp/portfolio-n8n.log; exit 1; }
    exit 0
  fi
  sleep 1
done
docker exec "$container" cat /tmp/portfolio-n8n.log
exit 1
