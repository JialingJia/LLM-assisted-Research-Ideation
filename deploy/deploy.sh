#!/bin/bash
# Build the app and put it live on Cloud Run. Run deploy/setup.sh once before.
#   deploy/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."
source deploy/config.sh

# - One instance at most: the library's files and the log panel belong to a single server.
#   With none in use it stops, and costs nothing.
# - CPU stays on after a response, because full papers are added in the background.
gcloud run deploy "$SERVICE" --source . --project "$PROJECT" --region "$REGION" --quiet \
  --service-account "$ACCOUNT" --allow-unauthenticated --labels "app=$SERVICE" \
  --cpu 1 --memory 2Gi --min-instances 0 --max-instances 1 --concurrency 20 \
  --no-cpu-throttling --cpu-boost --timeout 900 \
  --clear-volumes --clear-volume-mounts \
  --add-volume "name=library,type=cloud-storage,bucket=$BUCKET" \
  --add-volume-mount "volume=library,mount-path=/data" \
  --set-env-vars "DATA_DIR=/data,INDEX_DIR=/tmp/library,AWS_DEFAULT_REGION=us-east-1" \
  --set-secrets "AWS_ACCESS_KEY_ID=$SERVICE-aws-access-key-id:latest,AWS_SECRET_ACCESS_KEY=$SERVICE-aws-secret-access-key:latest,OPENALEX_API_KEY=$SERVICE-openalex-api-key:latest,APP_PASSWORD=$SERVICE-password:latest"
