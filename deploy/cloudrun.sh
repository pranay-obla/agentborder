#!/bin/zsh
# AgentBorder on Cloud Run + Firestore (region us-west1). Each step is separate so every billed
# action is a deliberate choice:
#   zsh deploy/cloudrun.sh setup      enable Firestore + create the (default) database (native, us-west1),
#                                     create an Artifact Registry repo and two service accounts
#   zsh deploy/secrets.sh             (you) upload API keys + signing keys to Secret Manager
#   zsh deploy/cloudrun.sh grant      give each service account only the secrets/roles it needs
#   zsh deploy/cloudrun.sh build      build the image with Cloud Build
#   zsh deploy/cloudrun.sh deploy     deploy suppliers (public, scale to zero) and gateway (private, 1 warm)
#   zsh deploy/cloudrun.sh proxy      open the private gateway on http://127.0.0.1:8600 (your Google login)
#   BILLING_ACCOUNT=XXXXXX-XXXXXX-XXXXXX zsh deploy/cloudrun.sh budget   $20 budget alert
#   zsh deploy/cloudrun.sh teardown   delete both services (Firestore data and secrets stay)
# Use your own Google Cloud project: export PROJECT=<your-project-id> first.
# Then on the laptop:  AB_GATEWAY=http://127.0.0.1:8600 .venv.nosync/bin/python -m agentborder.demo.run persuasion
#
# Cost shape (list prices, check before deploying): gateway min 1 instance, 1 vCPU / 512 MiB,
# request-based billing (idle instance billed at the idle rate) ~ $8-10 per 30 days; suppliers scale to
# zero; Firestore / Secret Manager / Cloud Build within free tiers at demo volume.
set -e
cd "${0:A:h}/.."
PROJECT=${PROJECT:-pranay-csci599-03}
REGION=${REGION:-us-west1}
NUM=$(gcloud projects describe $PROJECT --format='value(projectNumber)')
IMAGE=$REGION-docker.pkg.dev/$PROJECT/agentborder/agentborder:${TAG:-latest}
SUP_URL=https://agentborder-suppliers-$NUM.$REGION.run.app   # Cloud Run's deterministic URL
GW_SA=ab-gateway@$PROJECT.iam.gserviceaccount.com
SUP_SA=ab-suppliers@$PROJECT.iam.gserviceaccount.com
g() { echo "+ gcloud $*"; gcloud "$@" --project $PROJECT; }

case "$1" in
  setup)
    g services enable firestore.googleapis.com
    g firestore databases create --location=$REGION --type=firestore-native || true
    g artifacts repositories create agentborder --repository-format=docker --location=$REGION || true
    g iam service-accounts create ab-gateway --display-name="AgentBorder gateway" || true
    g iam service-accounts create ab-suppliers --display-name="AgentBorder demo suppliers" || true ;;
  grant)
    g projects add-iam-policy-binding $PROJECT --member=serviceAccount:$GW_SA --role=roles/datastore.user --condition=None
    for s in anthropic-api-key openai-api-key ab-key-passport-office ab-key-visa-desk; do
      g secrets add-iam-policy-binding $s --member=serviceAccount:$GW_SA --role=roles/secretmanager.secretAccessor || true
    done
    g secrets add-iam-policy-binding ab-key-passport-office --member=serviceAccount:$SUP_SA --role=roles/secretmanager.secretAccessor ;;
  build)
    g builds submit --tag $IMAGE . ;;
  deploy)
    # Suppliers: public (the gateway calls them like any outside agent), no API key at all, so the
    # public endpoint can't spend model credits; honest suppliers answer probes from scripted facts.
    g run deploy agentborder-suppliers --image $IMAGE --region $REGION --service-account $SUP_SA \
      --allow-unauthenticated --min-instances 0 --max-instances 2 --memory 512Mi \
      --command python --args=-m,agentborder.demo.suppliers --port 9400 \
      --set-env-vars "DEMO_SUPPLIERS_HOST=0.0.0.0,DEMO_SUPPLIERS_PORT=9400,DEMO_SUPPLIERS_BASE=$SUP_URL,DEMO_SUPPLIER_MODEL=none,AB_PEERS_FILE=/tmp/peers.json" \
      --set-secrets "AB_KEY_PASSPORT_OFFICE=ab-key-passport-office:latest"
    # Gateway: private (Cloud Run IAM; reach it with `proxy`), one warm instance, memory in Firestore.
    g run deploy agentborder-gateway --image $IMAGE --region $REGION --service-account $GW_SA \
      --no-allow-unauthenticated --min-instances 1 --max-instances 2 --memory 512Mi --cpu 1 \
      --port 8600 \
      --set-env-vars "^|^AB_HOST=0.0.0.0|AB_PORT=8600|AB_STORE=firestore|AB_PUBLIC_BASE=http://127.0.0.1:8600|AB_UPSTREAM_TEMPLATE=$SUP_URL/s/{0}/|AB_ALLOWED_UPSTREAM_HOSTS=${SUP_URL#https://}|AB_SECRET_NUMBERS=450000|AB_SECRET_STRINGS=ACME-PO-7731|AB_CANARIES=ACME-PO-7731|AB_PATROL=on|AB_PAPERWORK=on|AB_OFFICER=on|AB_DB_PATH=/tmp/unused.db" \
      --set-secrets "ANTHROPIC_API_KEY=anthropic-api-key:latest,OPENAI_API_KEY=openai-api-key:latest,AB_KEY_PASSPORT_OFFICE=ab-key-passport-office:latest,AB_KEY_VISA_DESK=ab-key-visa-desk:latest" ;;
  proxy)
    g run services proxy agentborder-gateway --region $REGION --port 8600 ;;
  budget)
    [ -n "$BILLING_ACCOUNT" ] || { echo "set BILLING_ACCOUNT"; exit 1; }
    g services enable billingbudgets.googleapis.com
    # Covers the whole billing account. To limit it to this project add --filter-projects=projects/$PROJECT
    # (it only works on the billing account the project is linked to); thresholds are added in a second call, as one create kept only the first.
    gcloud billing budgets create --billing-account=$BILLING_ACCOUNT --display-name="AgentBorder demo" \
      --budget-amount=20USD --threshold-rule=percent=0.5
    B=$(gcloud billing budgets list --billing-account=$BILLING_ACCOUNT --filter="displayName='AgentBorder demo'" --format="value(name)" | head -1)
    gcloud billing budgets update "$B" --add-threshold-rule=percent=0.9 --add-threshold-rule=percent=1.0 ;;
  teardown)
    g run services delete agentborder-gateway --region $REGION --quiet || true
    g run services delete agentborder-suppliers --region $REGION --quiet || true ;;
  *) sed -n 2,18p "$0"; exit 1 ;;
esac
