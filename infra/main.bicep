// Everything the project runs on, deployed with one command (see README).
// Subscription scope, because the resource group itself is created here.
// The monthly budget is set in the portal (Cost Management), not here.
targetScope = 'subscription'

@description('Region for all resources. Switzerland North keeps the data in Switzerland.')
param location string = 'switzerlandnorth'

@description('Object ID of the user who runs indexing and evaluation locally.')
param userPrincipalId string

@description('Name of the Foundry account, created beforehand with the CLI (see README).')
param aiAccountName string

resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: 'rg-parliament-rag'
  location: location
}

module resources 'resources.bicep' = {
  name: 'resources'
  scope: rg
  params: {
    location: location
    userPrincipalId: userPrincipalId
    aiAccountName: aiAccountName
  }
}

output resourceGroup string = rg.name
output openAiEndpoint string = resources.outputs.openAiEndpoint
output searchEndpoint string = resources.outputs.searchEndpoint
