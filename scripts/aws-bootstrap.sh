#!/usr/bin/env bash
# One-time AWS preparation for SENTRIQ. Safe to re-run (idempotent).
#
# Creates ONLY the Terraform remote-state bucket (versioned, encrypted, private).
# Everything else (VPC, EKS, ECR, budget) is created by `terraform apply` in deploy/terraform.
#
# Usage:  AWS_PROFILE=sentriq AWS_REGION=ap-south-1 scripts/aws-bootstrap.sh
set -euo pipefail

REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-ap-south-1}}"
ENVIRONMENT="${SENTRIQ_ENV:-dev}"

command -v aws >/dev/null || { echo "aws CLI is required" >&2; exit 1; }

identity="$(aws sts get-caller-identity --output json)" || {
  echo "AWS credentials are not configured. Run 'aws configure sso' (or 'aws configure') first." >&2
  exit 1
}
account_id="$(printf '%s' "$identity" | python3 -c 'import json,sys; print(json.load(sys.stdin)["Account"])')"
caller_arn="$(printf '%s' "$identity" | python3 -c 'import json,sys; print(json.load(sys.stdin)["Arn"])')"
case "$caller_arn" in
  *":root") echo "Refusing to run as the account root user. Use an IAM Identity Center / IAM admin user." >&2; exit 1 ;;
esac

bucket="sentriq-tfstate-${account_id}-${REGION}"
echo "Account : ${account_id}"
echo "Caller  : ${caller_arn}"
echo "Region  : ${REGION}"
echo "Bucket  : ${bucket}"

if aws s3api head-bucket --bucket "$bucket" 2>/dev/null; then
  echo "State bucket already exists."
else
  if [ "$REGION" = "us-east-1" ]; then
    aws s3api create-bucket --bucket "$bucket" --region "$REGION" >/dev/null
  else
    aws s3api create-bucket --bucket "$bucket" --region "$REGION" \
      --create-bucket-configuration "LocationConstraint=${REGION}" >/dev/null
  fi
  echo "Created state bucket."
fi

aws s3api put-public-access-block --bucket "$bucket" --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-versioning --bucket "$bucket" --versioning-configuration Status=Enabled
aws s3api put-bucket-encryption --bucket "$bucket" --server-side-encryption-configuration \
  '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'

backend_file="$(dirname "$0")/../deploy/terraform/backend.hcl"
cat > "$backend_file" <<HCL
bucket       = "${bucket}"
key          = "sentriq/${ENVIRONMENT}/terraform.tfstate"
region       = "${REGION}"
use_lockfile = true
encrypt      = true
HCL
echo "Wrote ${backend_file}"
echo
echo "Next:"
echo "  cd deploy/terraform"
echo "  cp terraform.tfvars.example terraform.tfvars   # then edit it"
echo "  terraform init -backend-config=backend.hcl"
echo "  terraform plan -out tfplan && terraform apply tfplan"
