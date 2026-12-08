output "api_url" {
  value = google_cloud_run_v2_service.api.uri
}

output "agent_service_accounts" {
  value = { for k, v in google_service_account.agent : k => v.email }
}
