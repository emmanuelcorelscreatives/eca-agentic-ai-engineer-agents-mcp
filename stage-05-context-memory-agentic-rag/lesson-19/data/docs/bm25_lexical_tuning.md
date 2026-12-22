id: DOC-10
title: BM25 Lexical Ranking & Term Saturation Tuning
category: Retrieval Guide
tags: bm25, lexical-search, tfidf, k1, b, exact-match

Okapi BM25 scores documents by combining Inverse Document Frequency (IDF) with saturating term frequency (k1=1.5) and document length normalization (b=0.75).
Because rare exact tokens receive very high IDF weights, BM25 dominates searches for error codes, SKU identifiers, function names, and CLI flags where semantic embeddings often blur exact symbols.
