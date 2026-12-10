# Security design

SENTRIQ uses short-lived JWTs and role-based authorization. The analyst receives untrusted log data in a delimited block and cannot perform cluster actions. The executor accepts only typed allow-listed catalogue actions and refuses unapproved or expired remediations. Kubernetes uses separate read-only collector and namespaced executor identities.
