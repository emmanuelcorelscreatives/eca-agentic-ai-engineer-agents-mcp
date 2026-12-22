id: DOC-12
title: Agentic RAG Self-Routing Loop Specification
category: Architecture
tags: agentic-rag, query-decomposition, relevance-grading, self-routing

Classic single-shot RAG runs one static retrieval call and passes whatever chunks come back straight to the LLM.
Agentic RAG upgrades retrieval into an active loop: Plan the query, Retrieve with Hybrid RRF, Grade chunk relevance against every question facet, Decompose or Rewrite missing facets into targeted sub-queries, Re-Retrieve, and Synthesize a grounded answer with explicit document citations.
