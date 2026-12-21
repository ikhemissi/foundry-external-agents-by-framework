# The sample's own resources: the orders MCP server and the same order-desk agent built with three frameworks, each in
# its own container app with its own identity and OpenTelemetry agent ID (gen_ai.agent.id). Foundry doesn't host or
# call them: it matches their traces in Application Insights to the external-agent registrations made by
# hooks/postdeploy/20-register-external-agents.sh.

variable "orders_mcp_image" {
  description = "The image azd deployed (SERVICE_ORDERS_MCP_IMAGE_NAME). Empty before the first deployment."
  type        = string
}

variable "agent_images" {
  description = "The images azd deployed, by framework (SERVICE_AGENT_<FRAMEWORK>_IMAGE_NAME). Empty before the first deployment."
  type        = map(string)
}

variable "capture_message_content" {
  description = "Whether the agents put prompts, responses and tool arguments in their spans (CAPTURE_MESSAGE_CONTENT); trace-based evaluation needs them."
  type        = bool
}

locals {
  # Framework => the agent's OpenTelemetry ID, also its name in Foundry.
  agents = {
    maf       = "order-desk-maf"
    langgraph = "order-desk-langgraph"
    crewai    = "order-desk-crewai"
  }
}

# The agents answer only the deployer's address: they call a paid model and have no sign-in of their own.
data "http" "deployer_ip" {
  url = "https://api.ipify.org"
}

module "orders_mcp" {
  source                        = "./modules/container-app"
  name                          = "ca-orders-mcp-${local.token}"
  azd_service_name              = "orders-mcp"
  image                         = var.orders_mcp_image
  port                          = 8080
  resource_group_name           = azurerm_resource_group.main.name
  location                      = var.location
  tags                          = local.tags
  container_apps_environment_id = module.container_apps_environment.id
  registry_server               = module.container_registry.login_server
  registry_pull_identity_id     = module.container_registry.pull_identity_id

  env = { OTEL_SERVICE_NAME = "orders-mcp" }
}

module "agent" {
  source   = "./modules/container-app"
  for_each = local.agents

  name                          = "ca-agent-${each.key}-${local.token}"
  azd_service_name              = "agent-${each.key}"
  image                         = var.agent_images[each.key]
  port                          = 8080
  external                      = true
  allowed_ip_ranges             = ["${chomp(data.http.deployer_ip.response_body)}/32"]
  cpu                           = 0.5
  memory                        = "1Gi"
  resource_group_name           = azurerm_resource_group.main.name
  location                      = var.location
  tags                          = local.tags
  container_apps_environment_id = module.container_apps_environment.id
  registry_server               = module.container_registry.login_server
  registry_pull_identity_id     = module.container_registry.pull_identity_id

  application_insights_connection_string = module.monitoring.application_insights_connection_string

  env = {
    AGENT_ID                = each.value
    OTEL_SERVICE_NAME       = each.value
    MODEL_ENDPOINT          = module.foundry.openai_endpoint
    MODEL_DEPLOYMENT        = module.foundry.model_deployment_name
    ORDERS_MCP_URL          = "${module.orders_mcp.url}/mcp"
    CAPTURE_MESSAGE_CONTENT = tostring(var.capture_message_content)
  }

  role_assignments = {
    # Formerly "Azure AI User"; its data actions (Microsoft.CognitiveServices/*) include calling the model.
    model     = { scope = module.foundry.account_id, role = "Foundry User" }
    telemetry = { scope = module.monitoring.application_insights_id, role = "Monitoring Metrics Publisher" }
  }
}

output "ORDERS_MCP_URL" { value = "${module.orders_mcp.url}/mcp" }
output "AGENT_MAF_URL" { value = module.agent["maf"].url }
output "AGENT_LANGGRAPH_URL" { value = module.agent["langgraph"].url }
output "AGENT_CREWAI_URL" { value = module.agent["crewai"].url }
output "FOUNDRY_OPENAI_ENDPOINT" { value = module.foundry.openai_endpoint }
