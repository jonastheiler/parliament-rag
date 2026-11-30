// Everything the project runs on, deployed with one command (see README).
// Subscription scope, because the resource group itself is created here.
// The monthly budget is set in the portal (Cost Management), not here.
targetScope = 'subscription'

@description('Region for all resources. Switzerland North keeps the data in Switzerland.')
param location string = 'switzerlandnorth'

resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: 'rg-parliament-rag'
  location: location
}

output resourceGroup string = rg.name
