# parliament-rag

Ask questions about Swiss Parliament Motionen and Postulate, and get answers that cite their sources. Retrieval runs on Azure AI Search, generation on Azure OpenAI, all in the Switzerland North region. The texts come from the open [ws.parlament.ch](https://ws.parlament.ch/odata.svc) API.

Status: M0 (Azure setup). Not an official publication of the Swiss Parliament.

## Setup

Needs [uv](https://docs.astral.sh/uv/) and the [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli).

```sh
az login
az deployment sub create --location switzerlandnorth --template-file infra/main.bicep
```

This creates the resource group `rg-parliament-rag`. Set a monthly budget with email alerts in the portal under Cost Management → Budgets first. A budget only alerts, it never stops spending.

## Key ideas

- **Infrastructure as code:** every Azure resource is in `infra/main.bicep`, so the whole stack can be rebuilt or deleted with one command.
- **Cost guard first:** free and scale-to-zero tiers, and one resource group that `az group delete` removes in one go.
- **Data residency:** one region, Switzerland North. Azure OpenAI deployment types decide where inference runs. `Standard` stays in the region, `DataZoneStandard` in a geographic zone, `GlobalStandard` anywhere in Azure. A new subscription gets regional quota for embeddings but only global quota for chat models. So embeddings use `Standard` and the chat model uses `GlobalStandard`. A bank would request regional chat quota instead.
