# Next steps

1. Finish the production retrieval layer. Version stored embeddings by model, add collections and source scopes, and build a persistent per-workspace FAISS index from authorized chunks. Create, delete, and re-index under a scoped lock. Test cross-workspace retrieval and recovery after index interruption.
2. Add a durable dispatch and checkpoint mechanism. Test worker termination during ingestion and analysis, and retry with idempotent writes.
3. Add AI-assisted verification, then run a live provider smoke test with explicitly configured credentials. Build the single-agent and multi-agent evaluation suite against the synthetic corpus.
4. Add workflow templates, true event streaming, an agent observatory, usage analytics, notification history, and membership administration.
5. Expand browser, accessibility, recovery, and deployment verification before external hosting.
