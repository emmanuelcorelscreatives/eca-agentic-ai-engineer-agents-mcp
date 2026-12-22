id: DOC-07
title: Reducing P99 Inference & Retrieval Tail Latency
category: Performance Guide
tags: latency, p99, performance, optimization, tail-latency, caching

High tail latency degrades interactive agent responsiveness even when median response time looks healthy.
Eliminate P99 spikes by pre-warming runtime pools, enabling HTTP keep-alive connections, caching repeated retrieval queries, and fanning out independent tool calls asynchronously.
Track P50, P95, and P99 histograms separately so rare bottlenecks never hide behind averages.
