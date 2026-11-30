# parliament-rag

Ask questions about Swiss Parliament Motionen and Postulate, and get answers that cite their sources. Retrieval runs on Azure AI Search, generation on Azure OpenAI, all in the Switzerland North region. The texts come from the open [ws.parlament.ch](https://ws.parlament.ch/odata.svc) API.

Status: M1 (data, chunks, eval set). Not an official publication of the Swiss Parliament.

## Data

The parliament's API needs a key, set as `PARL_API_KEY`.

```sh
uv run python -m parliament_rag.data    # ~5 min: 5,863 Motionen and Postulate since 2020
uv run python -m parliament_rag.chunk   # 22.5k chunks
```

Each business has three sections: the submitted text, the reasons, and the Federal Council's answer. A chunk never mixes sections. Long sections are split at paragraph breaks, and every chunk starts with the business number, title and section, so it makes sense on its own.

`eval/questions.jsonl` holds 44 hand-written questions with the business numbers that answer them. They are worded differently from the titles, so keyword search can't win by simply matching words. Four have no answer in the corpus, to test whether the system admits it doesn't know.

## Azure setup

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
