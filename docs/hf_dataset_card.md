---
pretty_name: Amazon Electronics and Cell Phones catalogue, with embeddings
language:
  - en
license: unknown
size_categories:
  - 10K<n<100K
source_datasets:
  - milistu/AMAZON-Products-2023-Arabic
task_categories:
  - text-retrieval
tags:
  - e-commerce
  - product-search
  - embeddings
  - dvc
---

# Amazon Electronics and Cell Phones catalogue, with embeddings

The product catalogue and embeddings used by the
[Shopping Assistant](https://github.com/AhmedMostafa167/Shopping-Assistant) project, a conversational
shopping agent with hybrid search and long-term memory. They are published here so its results can be
reproduced with no API key.

## Contents

| File | Rows | What it is |
| --- | --- | --- |
| Catalogue (CSV) | 12,730 | `parent_asin`, `title`, `description`, `filename`, `store`, `average_rating`, `rating_number`, `price`, `image` (an image URL) |
| Embeddings (Parquet) | 12,730 | `parent_asin` and a 1,024-dimension `embedding` of "title\ndescription", made with Cohere `embed-english-v3.0` (input type `search_document`); the model is recorded in the file's metadata |

The files are stored as a [DVC](https://dvc.org) remote, under their content hashes, so they have no
file names here:

- Catalogue: [`files/md5/7e/74a15c1c0efa2a80abc1c142f65fa5`](https://huggingface.co/datasets/Ahmed167/amazon-products-agentic-rag/resolve/main/files/md5/7e/74a15c1c0efa2a80abc1c142f65fa5)
- Embeddings: [`files/md5/c7/87770874ea4b5658ac6e917aeedc8c`](https://huggingface.co/datasets/Ahmed167/amazon-products-agentic-rag/resolve/main/files/md5/c7/87770874ea4b5658ac6e917aeedc8c)

The easiest way to get them with their names is from the project repository:

```bash
git clone https://github.com/AhmedMostafa167/Shopping-Assistant.git && cd Shopping-Assistant
dvc pull    # data/catalogue/electronics_cellphones.csv and data/embeddings/electronics_cellphones.parquet
```

## How they were made

The project's DVC pipeline (`dvc.yaml`) streams
[milistu/AMAZON-Products-2023-Arabic](https://huggingface.co/datasets/milistu/AMAZON-Products-2023-Arabic) at
revision `2f1fc65a9dbfd9e1be0d28b9a8279a307119961f`, keeps the `meta_Electronics` and
`meta_Cell_Phones_and_Accessories` products and nine columns, and drops the 13 rows the application's product
validation rejects (no store, or no description). It then embeds every product. `dvc.lock` in the repository
records the exact inputs and outputs.

## Source and terms

This is a 12,730-row subset of [milistu/AMAZON-Products-2023-Arabic](https://huggingface.co/datasets/milistu/AMAZON-Products-2023-Arabic),
which is built on the **Amazon Reviews 2023** dataset from the McAuley Lab at UC San Diego (Hou et al., 2024,
"Bridging Language and Items for Retrieval and Recommendation", arXiv:2403.03952). The product data belongs to its
original sources. Neither the source dataset nor this subset states a license, and none is claimed here: use it
under the source datasets' terms, for research and non-commercial purposes. The embeddings were produced with
Cohere's API.
