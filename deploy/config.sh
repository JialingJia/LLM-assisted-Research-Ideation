# Shared by setup.sh and deploy.sh; each value can be set in the environment instead
PROJECT="${PROJECT:-research-ideation-tracking}"
REGION="${REGION:-us-central1}"
SERVICE="${SERVICE:-scholarqa}"
BUCKET="${BUCKET:-$PROJECT-$SERVICE-library}"
ACCOUNT="$SERVICE-run@$PROJECT.iam.gserviceaccount.com"
