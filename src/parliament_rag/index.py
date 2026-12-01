"""Embed all chunks and load them into an Azure AI Search index.

    python -m parliament_rag.index

The full 1536-number embeddings are cached in data/embeddings.npy (~20 min to build), so a
different DIMS only needs a new index, not new API calls.
"""

import os
from pathlib import Path

import numpy as np
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    VectorSearch,
    VectorSearchProfile,
)

from parliament_rag import chunk
from parliament_rag.retrieve import CREDENTIAL, DIMS, INDEX, embed, search_client, shorten

EMBEDDINGS_PATH = Path("data/embeddings.npy")
EMBED_BATCH = 100  # chunks per API call, ~40k tokens
UPLOAD_BATCH = 500  # documents per upload request


def embed_all(texts: list[str], path: Path = EMBEDDINGS_PATH) -> np.ndarray:
    if path.exists():
        return np.load(path)
    batches = []
    for start in range(0, len(texts), EMBED_BATCH):
        batches.append(embed(texts[start : start + EMBED_BATCH]))
        print(f"embedded {start + len(batches[-1])}/{len(texts)}", end="\r")
    vectors = np.concatenate(batches)
    np.save(path, vectors)
    return vectors


def schema(dims: int = DIMS) -> SearchIndex:
    string = SearchFieldDataType.STRING
    return SearchIndex(
        name=INDEX,
        fields=[
            SearchField(name="id", type=string, key=True),
            SearchField(name="number", type=string, filterable=True),
            SearchField(name="section", type=string, filterable=True),
            SearchField(name="title", type=string),
            SearchField(name="url", type=string),
            # The German analyzer reduces words to their stem and splits compounds,
            # so "Prämienverbilligung" also matches "Prämien" and "verbilligen".
            SearchField(name="content", type=string, searchable=True, analyzer_name="de.microsoft"),
            SearchField(
                name="vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.SINGLE),
                searchable=True,
                vector_search_dimensions=dims,
                vector_search_profile_name="hnsw",
                # Only the vector index is kept, not a second copy to return in results.
                stored=False,
            ),
        ],
        vector_search=VectorSearch(
            algorithms=[HnswAlgorithmConfiguration(name="hnsw-config")],
            profiles=[VectorSearchProfile(name="hnsw", algorithm_configuration_name="hnsw-config")],
        ),
    )


def main() -> None:
    chunks = chunk.load()
    vectors = shorten(embed_all(chunks["content"].tolist()), DIMS)

    indexes = SearchIndexClient(os.environ["SEARCH_ENDPOINT"], CREDENTIAL)
    if INDEX in indexes.list_index_names():
        indexes.delete_index(INDEX)  # a full rebuild keeps the schema and the data in step
    indexes.create_index(schema(DIMS))

    documents = chunks.to_dict("records")
    for doc, vector in zip(documents, vectors, strict=True):
        doc["vector"] = vector.tolist()
    client = search_client()
    for start in range(0, len(documents), UPLOAD_BATCH):
        client.upload_documents(documents[start : start + UPLOAD_BATCH])
        print(f"uploaded {start + UPLOAD_BATCH}/{len(documents)}", end="\r")

    stats = indexes.get_index_statistics(INDEX)
    print(f"\n{stats['documentCount']} documents, {stats['storageSize'] / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
