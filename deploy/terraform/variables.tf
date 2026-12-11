variable "region" {
  type        = string
  description = "AWS region."
  default     = "ap-south-1"
}

variable "environment" {
  type        = string
  description = "Environment name used in tags and resource names."
  default     = "dev"
}

variable "cluster_name" {
  type        = string
  description = "EKS cluster name."
  default     = "sentriq-dev"
}

variable "kubernetes_version" {
  type        = string
  description = "EKS Kubernetes version."
  default     = "1.31"
}

variable "vpc_cidr" {
  type    = string
  default = "10.0.0.0/16"
}

variable "node_instance_types" {
  type        = list(string)
  description = "Worker node instance types."
  default     = ["t3.medium"]
}

variable "node_capacity_type" {
  type        = string
  description = "ON_DEMAND or SPOT. SPOT is cheaper and fine for a demo cluster."
  default     = "ON_DEMAND"
  validation {
    condition     = contains(["ON_DEMAND", "SPOT"], var.node_capacity_type)
    error_message = "node_capacity_type must be ON_DEMAND or SPOT."
  }
}

variable "node_min_size" {
  type    = number
  default = 1
}

variable "node_desired_size" {
  type    = number
  default = 2
}

variable "node_max_size" {
  type    = number
  default = 3
}

variable "api_allowed_cidrs" {
  type        = list(string)
  description = "CIDRs allowed to reach the public EKS API endpoint. Restrict this to your own IP (x.x.x.x/32)."
  default     = ["0.0.0.0/0"]
}

variable "single_nat_gateway" {
  type        = bool
  description = "Use one NAT gateway instead of one per AZ. Cheaper; not highly available."
  default     = true
}

variable "ecr_image_retention" {
  type        = number
  description = "Number of images to keep per ECR repository."
  default     = 20
}

variable "budget_limit_usd" {
  type        = number
  description = "Monthly cost budget in USD. 0 disables the budget."
  default     = 100
}

variable "budget_alert_email" {
  type        = string
  description = "Email notified when the budget is 80% used or forecast to be exceeded. Required if budget_limit_usd > 0."
  default     = ""
}
