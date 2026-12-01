// The resources inside the resource group. No API keys anywhere: local auth is off and
// access goes through Entra ID roles (you now, the app's managed identity later).

param location string

@description('Object ID of the user who runs indexing and evaluation locally.')
param userPrincipalId string

@description('Name of the Foundry account, created beforehand with the CLI (see README).')
param aiAccountName string

// Globally unique names, stable across redeploys of the same resource group.
var suffix = uniqueString(resourceGroup().id)

// Foundry resource (kind AIServices): hosts the Azure OpenAI model deployments.
// It is created once by the CLI (see README), not here: on a new subscription, Azure's
// fraud check rejected every template deployment that defines the account (error
// 715-123420), while a direct create worked.
resource ai 'Microsoft.CognitiveServices/accounts@2024-10-01' existing = {
  name: aiAccountName
}

// 'Standard' keeps embedding calls in Switzerland North. Capacity is in 1000 tokens/minute.
resource embedding 'Microsoft.CognitiveServices/accounts/deployments@2024-10-01' = {
  parent: ai
  name: 'text-embedding-3-small'
  sku: {
    name: 'Standard'
    capacity: 350
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: 'text-embedding-3-small'
      version: '1'
    }
  }
}

// Free tier: 50 MB, 3 indexes, one per subscription.
resource search 'Microsoft.Search/searchServices@2023-11-01' = {
  name: 'srch-${suffix}'
  location: location
  sku: {
    name: 'free'
  }
  properties: {
    disableLocalAuth: true
  }
}

// Built-in role IDs: https://learn.microsoft.com/azure/role-based-access-control/built-in-roles
var roles = {
  openAiUser: '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd' // call model deployments
  searchIndexDataContributor: '8ebe5a00-799e-43f5-93ac-243d3dce84a7' // read and write documents
  searchServiceContributor: '7ca78c08-252a-4471-8644-bb5ff32d4ba0' // create and delete indexes
}

resource userOpenAi 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: ai
  name: guid(ai.id, userPrincipalId, roles.openAiUser)
  properties: {
    principalId: userPrincipalId
    principalType: 'User'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.openAiUser)
  }
}

resource userSearchData 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: search
  name: guid(search.id, userPrincipalId, roles.searchIndexDataContributor)
  properties: {
    principalId: userPrincipalId
    principalType: 'User'
    roleDefinitionId: subscriptionResourceId(
      'Microsoft.Authorization/roleDefinitions',
      roles.searchIndexDataContributor
    )
  }
}

resource userSearchService 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: search
  name: guid(search.id, userPrincipalId, roles.searchServiceContributor)
  properties: {
    principalId: userPrincipalId
    principalType: 'User'
    roleDefinitionId: subscriptionResourceId(
      'Microsoft.Authorization/roleDefinitions',
      roles.searchServiceContributor
    )
  }
}

output openAiEndpoint string = 'https://${ai.properties.customSubDomainName}.openai.azure.com/'
output searchEndpoint string = 'https://${search.name}.search.windows.net'
