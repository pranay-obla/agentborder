#!/bin/zsh
# Upload AgentBorder's secrets to Secret Manager. YOU run this (the values never pass through Claude):
#   zsh deploy/secrets.sh
# Reads API keys from .env and the signing keys from data/keys/ (created by the local gateway),
# so passports and visas issued locally and in the cloud are signed by the same offices.
# Prints only secret names, never values.
set -e
cd "${0:A:h}/.."
PROJECT=${PROJECT:-pranay-csci599-03}
put() {  # put <secret-name>  (value on stdin)
  if gcloud secrets describe $1 --project $PROJECT >/dev/null 2>&1; then
    gcloud secrets versions add $1 --project $PROJECT --data-file=- >/dev/null
  else
    gcloud secrets create $1 --project $PROJECT --replication-policy=automatic --data-file=- >/dev/null
  fi
  echo "stored: $1"
}
envval() { grep -E "^$1=" .env | head -1 | cut -d= -f2- | tr -d '"' | tr -d "'" }
[ -n "$(envval ANTHROPIC_API_KEY)" ] && envval ANTHROPIC_API_KEY | tr -d '\n' | put anthropic-api-key
[ -n "$(envval OPENAI_API_KEY)" ] && envval OPENAI_API_KEY | tr -d '\n' | put openai-api-key
put ab-key-passport-office < data/keys/passport_office.pem
put ab-key-visa-desk < data/keys/visa_desk.pem
