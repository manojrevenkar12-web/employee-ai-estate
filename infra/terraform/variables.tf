variable "project" {
  type    = string
  default = "employee-ai-estate"
}

variable "region" {
  type        = string
  description = "EU region: ticket text and usage data stay in the EU"
  default     = "europe-west1"
}

variable "image" {
  type    = string
  default = "europe-west1-docker.pkg.dev/employee-ai-estate/eae/eae:latest"
}

variable "agents" {
  type        = map(list(string))
  description = "One service account per agent, and the Google roles it may use (its gateway scopes live in configs/platform.yml)"

  default = {
    "eus-triage"   = ["roles/aiplatform.user"]
    "eus-resolver" = ["roles/aiplatform.user", "roles/secretmanager.secretAccessor"]
    "eus-answerer" = ["roles/aiplatform.user"]
  }
}
