"""Copy the paper library into the collection for the current embedding model.

Re-embeds every chunk of an existing collection. The source collection is only
read. Safe to stop and rerun: chunks already copied are skipped.

The copy is built under a temporary name and renamed when complete, because the
app adds any chunk it finds missing and would duplicate a half-built collection.

    cd backend && python reindex_embeddings.py
"""
import argparse
from concurrent.futures import ThreadPoolExecutor

import chromadb

from utils.llm import collection_name, make_embeddings

BATCH = 32

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", default="vector_store")
    parser.add_argument("--source", default="langchain", help="collection to copy from")
    parser.add_argument("--workers", type=int, default=2, help="keep low: 4 or more stalled the shared gateway")
    parser.add_argument("--limit", type=int, help="only copy this many chunks")
    args = parser.parse_args()

    client = chromadb.PersistentClient(args.store)
    source = client.get_collection(args.source)
    final_name = collection_name()
    if final_name in [str(name) for name in client.list_collections()]:
        raise SystemExit(f"{final_name} is already built")
    target = client.get_or_create_collection("building-" + final_name)
    done = set(target.get(include=[])["ids"])
    todo = [i for i in source.get(include=[])["ids"] if i not in done][:args.limit]
    print(f"{len(done)} chunks already copied, {len(todo)} to go", flush=True)

    embeddings = make_embeddings()
    embeddings.client = embeddings.client._client.with_options(max_retries=8).embeddings  # ride out gateway timeouts

    def embed(ids):
        rows = source.get(ids=ids, include=["documents", "metadatas"])
        return rows, embeddings.embed_documents(rows["documents"])

    batches = [todo[i:i + BATCH] for i in range(0, len(todo), BATCH)]
    step = args.workers * 4
    with ThreadPoolExecutor(args.workers) as pool:
        for start in range(0, len(batches), step):
            for rows, vectors in pool.map(embed, batches[start:start + step]):
                target.add(ids=rows["ids"], documents=rows["documents"],
                           metadatas=rows["metadatas"], embeddings=vectors)
            print(f"{target.count()} / {source.count()}", flush=True)

    if set(source.get(include=[])["ids"]) <= set(target.get(include=[])["ids"]):
        target.modify(name=final_name)
        print(f"Done: {final_name} is ready")
