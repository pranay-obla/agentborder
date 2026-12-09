#!/bin/zsh
# Local demo control: AgentBorder gateway (+ Visa Desk + dashboard) on :8600, demo suppliers on :9400.
#   zsh scripts/demo.sh up | down | restart-gateway | reset | status
# State (durable memory, buyer checkpoints, logs) lives in data/demo/.
cd "${0:A:h}/.." || exit 1
PY=.venv.nosync/bin/python
D=data/demo
mkdir -p $D
export AB_PORT=8600 AB_DB_PATH=$PWD/$D/agentborder.db AB_PEERS_FILE=$PWD/$D/peers.json
export AB_SECRET_NUMBERS=450000 AB_SECRET_STRINGS=ACME-PO-7731 AB_CANARIES=ACME-PO-7731
export AB_ALLOWED_UPSTREAM_HOSTS=127.0.0.1,localhost AB_PATROL=on AB_PAPERWORK=on AB_OFFICER=on
export DEMO_SUPPLIERS_PORT=9400
export AB_UPSTREAM_TEMPLATE='http://127.0.0.1:9210/c/{0}/{1}/'   # extra suppliers for scripts/officer_review.py

up_suppliers() {
  lsof -nP -iTCP:9400 -sTCP:LISTEN >/dev/null 2>&1 && return
  nohup $PY -m agentborder.demo.suppliers >> $D/suppliers.log 2>&1 &
  for i in {1..40}; do sleep 0.25; lsof -nP -iTCP:9400 -sTCP:LISTEN >/dev/null 2>&1 && break; done
}
up_gateway() {
  lsof -nP -iTCP:8600 -sTCP:LISTEN >/dev/null 2>&1 && return
  nohup $PY -m agentborder.gateway >> $D/gateway.log 2>&1 &
  for i in {1..40}; do sleep 0.25; curl -sf http://127.0.0.1:8600/healthz >/dev/null && break; done
}
down_gateway() { pkill -f "[Pp]ython[0-9.]* -m agentborder.gateway"; sleep 1; }

case "$1" in
  up)              up_suppliers; up_gateway
                   echo "suppliers: http://127.0.0.1:9400/s/<id>/"
                   echo "gateway:   http://127.0.0.1:8600   dashboard: http://127.0.0.1:8600/dashboard   approvals: http://127.0.0.1:8600/approvals" ;;
  down)            down_gateway; pkill -f "[Pp]ython[0-9.]* -m agentborder.demo.suppliers"; echo stopped ;;
  restart-gateway) down_gateway; echo "gateway stopped (memory stays in $D/agentborder.db)"; up_gateway; echo "gateway back up" ;;
  reset)           down_gateway; rm -f $D/agentborder.db*(N) $D/buyer_checkpoints.db*(N); echo "demo memory wiped"; up_gateway ;;
  status)          curl -s http://127.0.0.1:8600/healthz; echo; lsof -nP -iTCP:9400 -sTCP:LISTEN | tail -1 ;;
  *)               echo "usage: zsh scripts/demo.sh up|down|restart-gateway|reset|status"; exit 1 ;;
esac
