id: DOC-04
title: Context Window Token Budgeting & Compaction Architecture
category: Architecture
tags: context-engineering, tokens, sliding-window, compaction, context-rot

Long-running AI agents suffer from context rot when raw tool outputs fill the prompt window.
Enforce a strict token budget split: reserve 15% for pinned system invariants, 25% for rolling compacted summaries, and 60% for active working turns.
Trigger automatic compaction whenever utilization crosses 80% of the model context ceiling.
