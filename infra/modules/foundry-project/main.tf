# A Microsoft Foundry account (AI Services, key-based access disabled), one project, one chat model deployment, and
# the project's connection to Application Insights (tracing and evaluations in the Foundry portal). Callers use the
# model with an Entra identity and the "Foundry User" role on the account. Given a private endpoint (subnet and zones), the
# account also gets a private endpoint (hosted agents inside a virtual network need more, not covered here).

data "azurerm_client_config" "current" {}

locals {
  api_version = "2025-06-01"
  # Built rather than read: a data source would fail on `azd down`, after the predown hook deleted the group.
  resource_group_id = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/${var.resource_group_name}"
}

resource "azapi_resource" "account" {
  type      = "Microsoft.CognitiveServices/accounts@${local.api_version}"
  name      = var.account_name
  parent_id = local.resource_group_id
  location  = var.location
  tags      = var.tags

  identity {
    type = "SystemAssigned"
  }

  body = {
    kind = "AIServices"
    sku  = { name = "S0" }
    properties = {
      allowProjectManagement = true
      customSubDomainName    = var.account_name
      disableLocalAuth       = true
      publicNetworkAccess    = var.public_network_access_enabled ? "Enabled" : "Disabled"
    }
  }
}

resource "azapi_resource" "project" {
  type      = "Microsoft.CognitiveServices/accounts/projects@${local.api_version}"
  name      = var.project_name
  parent_id = azapi_resource.account.id
  location  = var.location
  tags      = var.tags

  identity {
    type = "SystemAssigned"
  }

  body = {
    properties = {
      displayName = var.project_name
    }
  }

  response_export_values = ["identity.principalId"]
}

resource "azapi_resource" "model" {
  type = "Microsoft.CognitiveServices/accounts/deployments@${local.api_version}"
  # Deployment names must not contain the reserved word "Microsoft".
  name      = var.model.name
  parent_id = azapi_resource.account.id

  body = {
    sku = {
      name     = var.model.sku
      capacity = var.model.capacity
    }
    properties = {
      model = {
        format  = "OpenAI"
        name    = var.model.name
        version = var.model.version
      }
      versionUpgradeOption = "NoAutoUpgrade"
      raiPolicyName        = "Microsoft.DefaultV2"
    }
  }

  # Concurrent operations on the same account fail with a conflict.
  depends_on = [azapi_resource.project]
}

# Foundry reads and writes the project's traces with its own identity (Entra), as Application Insights accepts only
# Entra-authenticated telemetry: the connection string goes in the metadata, no key
# (https://learn.microsoft.com/azure/foundry/observability/how-to/trace-ingestion-entra-authentication).
resource "azapi_resource" "appinsights_connection" {
  type      = "Microsoft.CognitiveServices/accounts/projects/connections@2026-11-01"
  name      = "appinsights"
  parent_id = azapi_resource.project.id
  # The azapi provider's embedded schema doesn't list ProjectManagedIdentity yet (azapi 2.x, December 2026).
  schema_validation_enabled = false

  body = {
    properties = {
      category = "AppInsights"
      target   = var.application_insights_id
      authType = "ProjectManagedIdentity"
      # The service stores false for this category regardless of the request (true would drift on every plan).
      isSharedToAll = false
      metadata = {
        ApiType                             = "Azure"
        ResourceId                          = var.application_insights_id
        ApplicationInsightsConnectionString = var.application_insights_connection_string
      }
    }
  }

  depends_on = [azapi_resource.model]
}

# Scheduled evaluations run as the project: Foundry User on the account lets its identity read the project's assets
# (creating an evaluation rule fails without it) and call the judge model (each scored item fails with 401 without it).
# Foundry User (formerly Azure AI User), by ID while the new names roll out.
data "azurerm_subscription" "current" {}

resource "azurerm_role_assignment" "project_foundry_user" {
  scope              = azapi_resource.account.id
  role_definition_id = "${data.azurerm_subscription.current.id}/providers/Microsoft.Authorization/roleDefinitions/53ca6127-db72-4b80-b1b0-d745d6d5456d"
  principal_id       = azapi_resource.project.output.identity.principalId
  principal_type     = "ServicePrincipal"
}

# Lets the Foundry portal (tracing, evaluations) read the traces, including GenAI content, and the project write its
# own (the connection above).
resource "azurerm_role_assignment" "project_traces" {
  for_each             = toset(["Log Analytics Reader", "Privileged Monitoring Data Reader", "Monitoring Metrics Publisher"])
  scope                = var.application_insights_id
  role_definition_name = each.value
  principal_id         = azapi_resource.project.output.identity.principalId
  principal_type       = "ServicePrincipal"
}

resource "azurerm_private_endpoint" "main" {
  count               = var.private_endpoint == null ? 0 : 1
  name                = "pe-${var.account_name}"
  resource_group_name = var.resource_group_name
  location            = var.location
  subnet_id           = var.private_endpoint.subnet_id
  tags                = var.tags

  private_service_connection {
    name                           = var.account_name
    private_connection_resource_id = azapi_resource.account.id
    subresource_names              = ["account"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name = "default"
    private_dns_zone_ids = [
      var.private_endpoint.private_dns_zone_ids["privatelink.cognitiveservices.azure.com"],
      var.private_endpoint.private_dns_zone_ids["privatelink.openai.azure.com"],
      var.private_endpoint.private_dns_zone_ids["privatelink.services.ai.azure.com"],
    ]
  }

  depends_on = [azapi_resource.appinsights_connection]
}
