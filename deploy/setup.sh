#!/bin/bash
# One-time Google Cloud setup: storage bucket, service account, secrets and a copy of the
# paper library. Safe to run again, for example to change the password or keys.
#   deploy/setup.sh
set -euo pipefail
cd "$(dirname "$0")/.."
source deploy/config.sh
g() { gcloud --project "$PROJECT" "$@"; }

echo "Setting up $SERVICE in $PROJECT ($REGION)"
g services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  secretmanager.googleapis.com storage.googleapis.com

g storage buckets describe "gs://$BUCKET" >/dev/null 2>&1 ||
  g storage buckets create "gs://$BUCKET" --location "$REGION" --uniform-bucket-level-access \
    --public-access-prevention --soft-delete-duration 0  # deleted PDFs are gone, not kept a week
g iam service-accounts describe "$ACCOUNT" >/dev/null 2>&1 ||
  g iam service-accounts create "$SERVICE-run" --display-name "$SERVICE on Cloud Run"
g storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member "serviceAccount:$ACCOUNT" --role roles/storage.objectUser >/dev/null

# Values go straight from the settings files or the keyboard to Secret Manager; none are printed
setting() { sed -nE "s/^(export )?$2[[:space:]]*=[[:space:]]*//p" "$1" | tail -1 | tr -d "\"'\r\n "; }
save_secret() {
  local name="$SERVICE-$1" value="$2"
  [ -n "$value" ] || { echo "No value for $name"; exit 1; }
  g secrets describe "$name" >/dev/null 2>&1 || g secrets create "$name" --replication-policy automatic
  if [ "$(g secrets versions access latest --secret "$name" 2>/dev/null || true)" != "$value" ]; then
    printf %s "$value" | g secrets versions add "$name" --data-file=- >/dev/null
  fi
  g secrets add-iam-policy-binding "$name" --member "serviceAccount:$ACCOUNT" \
    --role roles/secretmanager.secretAccessor >/dev/null
  echo "Saved $name"
}
AWS_FILE="$(setting .env BEDROCK_ENV_FILE)"
AWS_FILE="${AWS_FILE:-.env}"
save_secret aws-access-key-id "$(setting "$AWS_FILE" AWS_ACCESS_KEY_ID)"
save_secret aws-secret-access-key "$(setting "$AWS_FILE" AWS_SECRET_ACCESS_KEY)"
save_secret openalex-api-key "$(setting .env OPENALEX_API_KEY)"
read -rsp "Choose a password for the site: " PASSWORD; echo
save_secret password "$PASSWORD"

# Adds missing files only, so papers added on the live site are never overwritten
echo "Copying the paper library"
for folder in new_chunks new_papers; do
  g storage rsync --recursive --no-clobber "backend/$folder" "gs://$BUCKET/$folder" \
    --exclude '.*\.pdf$|.*\.DS_Store$'
done
echo "Done. Next: deploy/deploy.sh"
