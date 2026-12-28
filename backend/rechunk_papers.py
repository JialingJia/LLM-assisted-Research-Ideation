"""Split every downloaded paper into chunks again and bring the library's index up to date.

Run this after changing how papers are split (utils/preprocess.py), or to add
chunks that are missing. Chunks that come out the same are left alone. New
chunks are added and checked before outdated and duplicate ones are removed. The previous
chunk files are kept in new_chunks_old. Safe to stop and rerun. Needs the PDF of every paper.

    cd backend && python rechunk_papers.py
"""
import os

from app import CHUNKS_DIR, PAPERS_DIR, VECTOR_STORE_DIR, process_new_papers
from utils.preprocess import sanitize_text
from utils.rag_basic import load_processed_chunks, load_vector_store, update_vector_store


def rechunk():
    store = load_vector_store(VECTOR_STORE_DIR)
    if store is None:
        raise SystemExit("The library isn't ready; nothing was changed.")

    # The app deletes a paper's PDF once it is chunked, and without it the paper can't be split again
    sources = {os.path.basename(c.metadata["source"]) for c in load_processed_chunks(CHUNKS_DIR)}
    gone = [name for name in sources if name.endswith(".pdf") and not os.path.exists(os.path.join(PAPERS_DIR, name))]
    if gone:
        raise SystemExit(f"The PDFs of {len(gone)} papers are no longer stored; nothing was changed.")

    old_dir = CHUNKS_DIR + "_old"
    if not os.path.exists(old_dir):
        os.rename(CHUNKS_DIR, old_dir)
    process_new_papers()

    chunks = load_processed_chunks(CHUNKS_DIR)
    current = {sanitize_text(c.page_content) for c in chunks if not c.metadata.get("is_reference_section")}
    rechunked = {os.path.basename(c.metadata["source"]) for c in chunks}

    update_vector_store(store, chunks)
    rows = store.get()
    missing = current - set(rows["documents"])
    if missing:
        raise SystemExit(f"{len(missing)} chunks could not be added; outdated ones were kept. Run this again.")

    # Remove old versions of these papers' chunks, and all but one copy of any chunk
    outdated, seen = [], set()
    for row_id, text, metadata in zip(rows["ids"], rows["documents"], rows["metadatas"]):
        if text in seen or (text not in current and os.path.basename(metadata["source"]) in rechunked):
            outdated.append(row_id)
        seen.add(text)
    for i in range(0, len(outdated), 1000):
        store.delete(outdated[i:i + 1000])
    print(f"Done: removed {len(outdated)} outdated or duplicate chunks, {len(rows['ids']) - len(outdated)} in the store")


if __name__ == "__main__":
    rechunk()
