id: DOC-11
title: Reciprocal Rank Fusion (RRF) for Hybrid Search
category: Retrieval Guide
tags: rrf, hybrid-search, rank-fusion, bm25, embeddings

BM25 scores are unbounded positive floats while cosine similarities fall between -1 and 1, making naive weighted sums brittle.
Reciprocal Rank Fusion (RRF) ignores raw score scales and merges ranked lists using score = sum(1 / (k + rank)) with constant k=60.
Documents ranked highly by both lexical BM25 and dense semantic vectors rise cleanly to the top without manual score calibration.
