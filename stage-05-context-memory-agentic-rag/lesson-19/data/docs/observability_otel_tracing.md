id: DOC-14
title: Distributed OpenTelemetry Tracing for Multi-Step Agents
category: Observability
tags: opentelemetry, otel, tracing, spans, latency, evals

Instrument every agent step as an OpenTelemetry span carrying retrieval_mode, top_doc_ids, grader_pass_rate, rewrite_count, and latency_ms.
Correlating retrieval spans with final answer citations makes it effortless to pinpoint whether an agent failure came from bad retrieval or bad synthesis.
