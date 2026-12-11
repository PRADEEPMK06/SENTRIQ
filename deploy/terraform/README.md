# SENTRIQ on AWS (EKS)

Terraform creates: a VPC (2 AZs, one NAT gateway by default), an EKS cluster with a managed node
group, the EBS CSI driver (for PersistentVolumes), two private ECR repositories
(`sentriq-backend`, `sentriq-frontend`) and an optional monthly cost budget with email alerts.

> Cost: EKS control plane (~USD 73/month) + NAT gateway + two `t3.medium` nodes is roughly
> USD 150-200/month if left running. Use `node_capacity_type = "SPOT"`, and run
> `terraform destroy` after demos. The budget alert is a notification, not a hard stop.

## One-time account preparation (do this in the new AWS account)

1. Create the account and **enable MFA on the root user**. Do not use root afterwards.
2. In IAM Identity Center (or IAM) create an admin user for yourself. Prefer SSO:
   `aws configure sso --profile sentriq` then `aws sso login --profile sentriq`.
3. Confirm: `AWS_PROFILE=sentriq aws sts get-caller-identity`.
4. Optional but recommended: in *Billing > Billing preferences* turn on free-tier and
   cost alert emails.

Needed local tools: `aws` CLI v2, `terraform >= 1.10`, `kubectl`, `helm`, `docker`.

## Create the infrastructure

```bash
export AWS_PROFILE=sentriq AWS_REGION=ap-south-1
scripts/aws-bootstrap.sh                      # creates the encrypted S3 state bucket, writes backend.hcl

cd deploy/terraform
cp terraform.tfvars.example terraform.tfvars  # set api_allowed_cidrs to YOUR_IP/32 and the budget email
terraform init -backend-config=backend.hcl
terraform plan -out tfplan
terraform apply tfplan                        # ~15-20 minutes
$(terraform output -raw kubeconfig_command)   # points kubectl at the new cluster
kubectl get nodes
```

## Push images to ECR

```bash
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
REGISTRY=$ACCOUNT.dkr.ecr.$AWS_REGION.amazonaws.com
aws ecr get-login-password | docker login --username AWS --password-stdin $REGISTRY
TAG=$(git rev-parse --short HEAD)             # repositories are immutable: use unique tags, not "latest"
docker build -t $REGISTRY/sentriq-backend:$TAG backend   && docker push $REGISTRY/sentriq-backend:$TAG
docker build -t $REGISTRY/sentriq-frontend:$TAG frontend && docker push $REGISTRY/sentriq-frontend:$TAG
```

## Give SENTRIQ read-only access to the cluster

Once deployed, SENTRIQ needs only the read-only identity it already supports:
`scripts/make-readonly-kubeconfig.sh` (pods, pods/log, events, nodes). Keep
`EXECUTION_ENABLED=false` (Observe mode) on AWS until the approval flow is reviewed.

## Tear down

```bash
terraform destroy
```
ECR images and the state bucket are kept unless you delete them; the bucket costs cents per month.

## Not done yet (planned for the AWS phase)
- Helm values for EKS (ingress via AWS Load Balancer Controller, in-cluster PostgreSQL on EBS or RDS).
- GitHub Actions OIDC role to push images to ECR without long-lived keys.
