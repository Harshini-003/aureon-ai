# Database design

```mermaid
erDiagram
  USER ||--o{ MEMBERSHIP : joins
  WORKSPACE ||--o{ MEMBERSHIP : grants
  WORKSPACE ||--o{ DOCUMENT : contains
  DOCUMENT ||--o{ CHUNK : extracts
  WORKSPACE ||--o{ RUN : executes
  RUN ||--o{ EVENT : records
  RUN ||--o| DECISION : receives
  WORKSPACE ||--o{ AUDIT : records
```

The first slice stores report content and immutable source snapshots on the run record. Approval state is enforced transactionally.
