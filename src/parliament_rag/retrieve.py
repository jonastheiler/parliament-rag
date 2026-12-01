"""Find the chunks that best match a question: by keywords, by vectors, or both (hybrid).

Auth uses Entra ID everywhere (DefaultAzureCredential): `az login` locally, a managed
identity in Azure. The endpoints come from the Bicep outputs, set as environment variables.
"""

import os

import numpy as np
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from openai import AzureOpenAI

INDEX = "chunks"
EMBEDDING_MODEL = "text-embedding-3-small"  # the deployment name in infra/resources.bicep
# text-embedding-3 vectors can be shortened: keep the first DIMS numbers, then rescale to
# length 1. 1536 floats per chunk would not fit the free search tier, 256 do.
DIMS = 256
MODES = ["keyword", "vector", "hybrid"]

CREDENTIAL = DefaultAzureCredential()


def openai_client() -> AzureOpenAI:
    token = get_bearer_token_provider(CREDENTIAL, "https://cognitiveservices.azure.com/.default")
    return AzureOpenAI(
        azure_endpoint=os.environ["OPENAI_ENDPOINT"],
        azure_ad_token_provider=token,
        api_version="2024-10-21",
        max_retries=10,  # rate limits (429) are normal while embedding the whole corpus
    )


def search_client() -> SearchClient:
    return SearchClient(os.environ["SEARCH_ENDPOINT"], INDEX, CREDENTIAL)


def embed(texts: list[str], dims: int | None = None) -> np.ndarray:
    """One embedding per text; dims=None keeps the full 1536 numbers."""
    kwargs = {"dimensions": dims} if dims else {}
    response = openai_client().embeddings.create(model=EMBEDDING_MODEL, input=texts, **kwargs)
    return np.array([item.embedding for item in response.data], dtype=np.float32)


def shorten(vectors: np.ndarray, dims: int = DIMS) -> np.ndarray:
    """What the API's `dimensions` parameter does: truncate, then normalize to length 1."""
    short = vectors[:, :dims]
    return short / np.linalg.norm(short, axis=1, keepdims=True)


def search(question: str, mode: str = "hybrid", k: int = 10) -> list[dict]:
    """The top-k chunks for a question, best first."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    text = question if mode in ("keyword", "hybrid") else None
    vectors = []
    if mode in ("vector", "hybrid"):
        vector = embed([question], dims=DIMS)[0].tolist()
        vectors = [VectorizedQuery(vector=vector, k_nearest_neighbors=k, fields="vector")]
    # With both a text and a vector query, the service merges the two rankings itself
    # (Reciprocal Rank Fusion): that is all "hybrid" means.
    results = search_client().search(
        search_text=text,
        vector_queries=vectors,
        select=["id", "number", "section", "title", "url", "content"],
        top=k,
    )
    return [dict(r) for r in results]
