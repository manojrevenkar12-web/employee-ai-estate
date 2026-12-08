locals {
  services    = ["aiplatform.googleapis.com", "run.googleapis.com", "sqladmin.googleapis.com", "secretmanager.googleapis.com", "pubsub.googleapis.com", "bigquery.googleapis.com", "artifactregistry.googleapis.com"]
  agent_roles = flatten([for agent, roles in var.agents : [for role in roles : { agent = agent, role = role }]])
}

resource "google_project_service" "this" {
  for_each           = toset(local.services)
  service            = each.value
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "eae" {
  location      = var.region
  repository_id = "eae"
  format        = "DOCKER"
}

# One identity per agent: what each may do in Google Cloud is narrow, and the gateway enforces the rest per action.
resource "google_service_account" "agent" {
  for_each     = var.agents
  account_id   = each.key
  display_name = "Agent ${each.key}"
}

resource "google_project_iam_member" "agent" {
  for_each = { for r in local.agent_roles : "${r.agent}/${r.role}" => r }
  project  = var.project
  role     = each.value.role
  member   = "serviceAccount:${google_service_account.agent[each.value.agent].email}"
}

resource "google_service_account" "api" {
  account_id   = "eae-api"
  display_name = "Service-desk API"
}

resource "google_project_iam_member" "api" {
  for_each = toset(["roles/cloudsql.client", "roles/secretmanager.secretAccessor", "roles/pubsub.publisher", "roles/cloudtrace.agent"])
  project  = var.project
  role     = each.value
  member   = "serviceAccount:${google_service_account.api.email}"
}

resource "google_secret_manager_secret" "slack_signing" {
  secret_id = "slack-signing-secret"

  replication {
    user_managed {
      replicas {
        location = var.region
      }
    }
  }
}

resource "google_secret_manager_secret" "database_url" {
  secret_id = "database-url"

  replication {
    user_managed {
      replicas {
        location = var.region
      }
    }
  }
}

resource "google_sql_database_instance" "eae" {
  name                = "eae-postgres"
  database_version    = "POSTGRES_16"
  region              = var.region
  deletion_protection = true

  settings {
    tier              = "db-custom-2-7680"
    availability_type = "REGIONAL"

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
    }

    ip_configuration {
      ipv4_enabled = false
    }
  }
}

resource "google_sql_database" "eae" {
  name     = "eae"
  instance = google_sql_database_instance.eae.name
}

resource "google_pubsub_topic" "tickets" {
  name = "eae-tickets"
}

resource "google_pubsub_subscription" "tickets" {
  name                 = "eae-tickets-worker"
  topic                = google_pubsub_topic.tickets.id
  ack_deadline_seconds = 60

  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.dead.id
    max_delivery_attempts = 5
  }
}

resource "google_pubsub_topic" "dead" {
  name = "eae-tickets-dead-letter"
}

# Seat and adoption jobs read the vendors' usage exports from here.
resource "google_bigquery_dataset" "usage" {
  dataset_id                  = "ai_tool_usage"
  location                    = "EU"
  delete_contents_on_destroy  = false
  default_table_expiration_ms = 31536000000
}

resource "google_cloud_run_v2_service" "api" {
  name     = "eae-api"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.api.email

    scaling {
      min_instance_count = 1
      max_instance_count = 20
    }

    containers {
      image = var.image

      env {
        name  = "GOOGLE_GENAI_USE_VERTEXAI"
        value = "true"
      }

      env {
        name  = "GOOGLE_CLOUD_LOCATION"
        value = var.region
      }

      env {
        name  = "EAE_MODEL_SMALL"
        value = "google-vertex:gemini-2.5-flash"
      }

      env {
        name  = "EAE_MODEL_LARGE"
        value = "google-vertex:gemini-2.5-pro"
      }

      env {
        name = "SLACK_SIGNING_SECRET"

        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.slack_signing.secret_id
            version = "latest"
          }
        }
      }

      env {
        name = "DATABASE_URL"

        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.database_url.secret_id
            version = "latest"
          }
        }
      }
    }
  }
}
