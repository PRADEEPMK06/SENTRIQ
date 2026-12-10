# SENTRIQ AWS deployment

Terraform creates a VPC, NAT gateway and EKS cluster. Estimated cost: NAT gateway plus managed nodes can exceed USD 150/month; stop or destroy after demos.

```powershell
terraform init
terraform apply
terraform destroy
```
