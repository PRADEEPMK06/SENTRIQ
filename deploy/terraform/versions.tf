terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }

  # Remote state is optional until the AWS account exists. After running
  # scripts/aws-bootstrap.sh, copy backend.hcl.example to backend.hcl and run:
  #   terraform init -backend-config=backend.hcl
  backend "s3" {}
}

provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project   = "sentriq"
      ManagedBy = "terraform"
      Env       = var.environment
    }
  }
}
