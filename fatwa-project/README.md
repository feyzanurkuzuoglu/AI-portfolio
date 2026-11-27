# Turkish Fatwa Semantic Search with FAISS

A Turkish-language **semantic search prototype** for retrieving relevant question–answer entries from a fatwa dataset. The project uses multilingual sentence embeddings and **FAISS** to identify entries that are semantically related to a user’s question, even when the wording differs.

This notebook implements the **retrieval component of a potential Retrieval-Augmented Generation (RAG) system**. It does **not** currently generate answers with a large language model (LLM).

## Project Overview

The objective is to build an end-to-end data collection, preprocessing, and semantic retrieval prototype for Turkish religious question–answer content, focused on prayer (namaz). Rather than relying on exact keyword matches, the notebook embeds both the stored content and an incoming question into a shared vector space, then retrieves the closest entries.

**Pipeline:**

```text
Sorularla Islamiyet (prayer category)
        |
        v
Web scraping (scrape.py)
        |
        v
Raw JSONL (namaz_fetvalari.jsonl)
        |
        v
Cleaning and Q&A extraction (data_preprocessing.py)
        |
        v
Structured JSONL (fetva_data.jsonl)
        |
        v
Question + answer concatenation
        |
        v
Multilingual E5 embeddings
(mean pooling + L2 normalization)
        |
        v
FAISS IndexFlatIP index
        |
User question -> query-prefixed embedding -> top-k search
        |
        v
Retrieved original questions, answers, and similarity scores
```

## Tech Stack

- **Python** and **Jupyter Notebook / Google Colab**
- **Requests and BeautifulSoup** for web scraping and HTML parsing
- **Python regular expressions and JSON** for data cleaning and serialization
- **PyTorch** for model inference
- **Hugging Face Transformers** for tokenization and the embedding model
- **[`intfloat/multilingual-e5-base`](https://huggingface.co/intfloat/multilingual-e5-base)** as the multilingual text encoder
- **FAISS** for vector similarity search
- **Hugging Face Datasets** for loading and splitting the JSONL dataset
- **NumPy** for embedding-array operations
- **tqdm** for batch progress tracking

## Dataset

The notebook expects a local file named `fetva_data.jsonl` with one JSON object per line. Each record must include these fields:

```json
{"instruction": "A Turkish religious question", "output": "The corresponding answer"}
```

In the notebook's recorded run, the dataset contained **979** question–answer records. Questions and answers were combined before embedding:

```text
Soru: <instruction> Cevap: <output>
```

### Data Collection and Preprocessing

The data was collected from the [prayer category of Sorularla Islamiyet](https://sorularlaislamiyet.com/kategoriler/fikih/namaz).

- `scrape.py` traverses up to 50 category pages, filters candidate article URLs, extracts question titles, details and answers, and writes `namaz_fetvalari.jsonl`. It pauses for one second after each article request.
- `data_preprocessing.py` removes recurring signatures, normalizes whitespace, splits at the first `Cevap:` boundary, removes the leading `Soru:` label, and filters short entries and answers containing selected redirect/link phrases. It writes `fetva_data.jsonl` with `instruction` and `output` fields.

| Preprocessing outcome | Records |
|---|---:|
| Raw collected records | 1,499 |
| Excluded by redirect/link phrase filter | 519 |
| Excluded by minimum-length filter | 1 |
| Unparseable records | 0 |
| Retained records | 979 (65.31%) |

Re-running the supplied preprocessing script against the supplied raw snapshot reproduced the processed dataset byte-for-byte. These counts describe that snapshot, not the current website. The script does not perform global deduplication; the processed snapshot contains 978 distinct records among 979 entries. Phrase-based filtering may also discard otherwise useful answers.

**Data availability and attribution:** The underlying Q&A content belongs to its respective rights holders. Redistribution permission has not been verified. Raw and processed snapshots should only be committed if redistribution is permitted. Otherwise, obtain an authorized local dataset or regenerate it only if the site's terms and access rules allow collection. The current scraper does not retain article URLs in the records, limiting per-answer provenance.

## How It Works

1. **Load the data:** Read the JSONL records and retain their original questions and answers.
2. **Encode the records:** Apply the `passage: ` prefix to stored documents. Tokenize with a maximum sequence length of **512** tokens; compute **mean-pooled** transformer embeddings and apply **L2 normalization**.
3. **Build the vector index:** Insert the embeddings into `faiss.IndexFlatIP`.
4. **Search:** Embed a user question using the `query: ` prefix (`is_query=True`) and retrieve the **top 2** nearest entries by inner-product similarity.
5. **Display results:** Print the matched source question, a preview of its original answer, and the similarity score.

Because the vectors are normalized, inner-product similarity corresponds to **cosine similarity** (subject to numerical precision).

### Recorded Notebook Configuration

| Setting | Value |
|---|---|
| Embedding model | `intfloat/multilingual-e5-base` |
| Indexed records | 979 |
| Embedding dimensions | 768 |
| Embedding batch size | 32 |
| Maximum token length | 512 |
| FAISS index | `IndexFlatIP` (exact inner-product search) |
| Retrieved results | Top 2 |
| Inference device | CUDA when available, otherwise CPU |

## Getting Started

### 1. Prepare the project

Keep the scripts, notebook and local dataset in the same working directory:

```text
.
├── README.md
├── scrape.py
├── data_preprocessing.py
├── fetva_faiss_rag.ipynb
├── namaz_fetvalari.jsonl  # Optional local raw snapshot
└── fetva_data.jsonl       # Required local processed dataset
```

### 2. Install dependencies and prepare data

For a local CPU-based environment:

```bash
pip install requests beautifulsoup4 torch transformers datasets numpy tqdm faiss-cpu notebook
```

The notebook contains a `! pip install faiss-gpu` cell from its original environment. If using `faiss-cpu`, skip or replace that cell. GPU-compatible FAISS packages depend on platform and CUDA environment; the current index itself is a CPU index.

If you already have an authorized copy of `fetva_data.jsonl`, skip data preparation. If you have the raw snapshot, run only the preprocessing command. Otherwise, where collection is permitted, run the following commands from the project directory:

```bash
python scrape.py
python data_preprocessing.py
```

The first command creates `namaz_fetvalari.jsonl`; the second creates `fetva_data.jsonl`. Live scraping depends on site availability and HTML structure, and may produce different record counts. Review the site's terms and access rules before running the scraper.

### 3. Run the notebook

Open `fetva_faiss_rag.ipynb` in Jupyter Notebook or Google Colab, make `fetva_data.jsonl` accessible from the notebook's current working directory, and run the cells in order.

The notebook downloads the E5 model on first use, so an internet connection is needed for the initial model load. A GPU can speed up embedding inference but is not required for the PyTorch model to run.

### 4. Try a question

The recorded example searches for:

```text
kadınlar namazda nasıl giyinmeli?
```

The notebook prints the two most similar stored entries, including their original questions, abbreviated answers, and similarity scores. Similarity scores and rankings depend on the query and indexed dataset. These scores are **not** measured accuracy or a retrieval-quality benchmark.

## E5 Query and Passage Encoding

The E5 model distinguishes search queries from indexed documents using the `query: ` and `passage: ` prefixes. The notebook uses the `is_query` argument in `get_embeddings()` to apply the appropriate prefix.

The example search encodes the user question as follows:

```python
question_vector = get_embeddings([question], is_query=True)
```

Stored question–answer documents use the default `passage: ` prefix. Both queries and passages are encoded into the same normalized vector space for similarity search with FAISS.

## Current Scope and Limitations

- **Retrieval only:** There is no generative model, answer synthesis, or complete RAG pipeline yet.
- **No reported retrieval benchmark:** The notebook demonstrates retrieval with a sample question, but does not evaluate Recall@k, MRR, nDCG, or other retrieval metrics.
- **Train/test split is exploratory:** A seeded 90/10 split (881/98 records) appears in a separate cell, but the retrieval index is built from all 979 records, and the split is not used for a held-out retrieval evaluation.
- **Data provenance and duplicates:** Article URLs are not preserved, and global deduplication is not implemented.
- **No index persistence:** Embeddings and the FAISS index are created in memory on each run; the notebook does not save or reload a persistent index.
- **Truncation:** Inputs beyond 512 tokens are truncated during embedding.
- **Source quality matters:** The retrieved entries reflect the content and reliability of the supplied dataset. Similarity is not evidence of religious or factual correctness.

## Possible Next Steps

- Preserve article URLs and deduplicate records before indexing.
- Implement a dedicated evaluation set with relevance labels and retrieval metrics.
- Separate retrieval documents from evaluation queries to prevent leakage.
- Save and reload the FAISS index and its associated document metadata.
- Add a simple search interface or API.
- Optionally connect the retriever to an LLM to build a full, source-grounded RAG pipeline with citations.

## Repository Contents

- `scrape.py` — collects Turkish prayer-related Q&A content from the source website.
- `data_preprocessing.py` — cleans and converts raw records into structured question–answer pairs.
- `fetva_faiss_rag.ipynb` — final E5-based retrieval notebook with passage/query prefixes, FAISS indexing and sample searches.
- `namaz_fetvalari.jsonl` — optional raw snapshot, generated by the scraper or supplied locally with permission.
- `fetva_data.jsonl` — required processed dataset, generated by preprocessing or supplied locally with permission.

The earlier MiniLM notebook and unused intermediate JSONL file are not required for the final pipeline.

## Disclaimer

This project is a **technical demonstration of semantic information retrieval**, not a religious advisory service. Retrieved content should be checked against its original source and should not be treated as a verified ruling solely because it was returned by the search system.

