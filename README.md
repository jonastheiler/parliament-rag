# parliament-rag

Ask questions about Swiss Parliament Motionen and Postulate, and get answers that cite their sources. Retrieval runs on Azure AI Search, generation on Azure OpenAI, all in the Switzerland North region. The texts come from the parliament's open API (ws.parl.ch).

Status: M2 in progress (retrieval). Not an official publication of the Swiss Parliament.

## Data

The parliament's API needs a key, set as `PARL_API_KEY`.

```sh
uv run python -m parliament_rag.data    # ~3 min: 3,490 Motionen and Postulate since 2023
uv run python -m parliament_rag.chunk   # 9,188 chunks
```

Each business is split into two sections: the submitted text and the Federal Council's answer. A chunk never mixes sections. Long sections are split at paragraph breaks, and every chunk starts with the business number, title and section, so it makes sense on its own.

The corpus is sized for the free search tier (50 MB for text and vectors together). Data from 2020 onwards with the submitter's reasons (Begründung) made a 77 MB keyword index before any vectors. From 2023 onwards without the reasons, it takes 21 MB.

`eval/questions.jsonl` holds 44 hand-written questions with the business numbers that answer them. They are worded differently from the titles, so keyword search can't win by simply matching words. Four have no answer in the corpus, to test whether the system admits it doesn't know.

## Azure setup

Needs [uv](https://docs.astral.sh/uv/) and the [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli). Set a monthly budget with email alerts in the portal under Cost Management → Budgets first. A budget only alerts, it never stops spending.

```sh
az login
az group create -n rg-parliament-rag -l switzerlandnorth
# Created by the CLI, not Bicep: see the comment in infra/resources.bicep.
az cognitiveservices account create -n <ai-name> -g rg-parliament-rag -l switzerlandnorth \
  --kind AIServices --sku S0 --custom-domain <ai-name>
az resource update -g rg-parliament-rag -n <ai-name> \
  --resource-type Microsoft.CognitiveServices/accounts --set properties.disableLocalAuth=true
az deployment sub create --location switzerlandnorth --template-file infra/main.bicep \
  --parameters aiAccountName=<ai-name> userPrincipalId=$(az ad signed-in-user show --query id -o tsv)
```

Bicep deploys the embedding model, the search service and your access roles. There are no keys: set the two endpoints from the deployment outputs, and the code signs in with your `az login`.

```sh
export OPENAI_ENDPOINT=https://<ai-name>.openai.azure.com/
export SEARCH_ENDPOINT=https://srch-<suffix>.search.windows.net
uv run python -m parliament_rag.index      # embed all chunks, build the index
uv run python -m parliament_rag.evaluate   # keyword vs vector vs hybrid
```

## Retrieval results

40 questions with answers, top 10 chunks. A hit counts the rank of the first correct business.

| mode | hit@1 | hit@5 | MRR |
|---|---|---|---|
| keyword (German analyzer) | 0.53 | 0.65 | 0.58 |
| vector | pending | | |
| hybrid | pending | | |

## Key ideas

- **Infrastructure as code:** the Azure resources are in `infra/`, so the stack can be rebuilt or deleted with a few commands.
- **No keys:** local auth is off on both services. Access goes through Entra ID roles, for your user now and for the app's managed identity later.
- **Cost guard first:** free and scale-to-zero tiers, and one resource group that `az group delete` removes in one go.
- **Data residency:** one region, Switzerland North. Azure OpenAI deployment types decide where inference runs. `Standard` stays in the region, `DataZoneStandard` in a geographic zone, `GlobalStandard` anywhere in Azure. A new subscription gets regional quota for embeddings but only global quota for chat models. So embeddings use `Standard` and the chat model uses `GlobalStandard`. A bank would request regional chat quota instead.
- **Shortened embeddings:** text-embedding-3 vectors keep working when cut to their first numbers and rescaled to length 1. The full vectors are cached once, so other sizes cost no new API calls.
