# Week 6: Indexes and Explain Analyze

## Before Adding Indexes

![Before adding indexes](screenshots/performance-before.png)

## After Adding Indexes

![After adding indexs](screenshots/performance-after.png)

## Comparison

Before adding the migration indexes, PostgreSQL had no index on the foreign key `families.barangay_id`, so it performed a `Parallel Seq Scan on families` across all 200,000 rows and discarded 133,624 non-matching rows (79.711 ms parallel warm cache). After adding `ix_families_barangay_id`, `ix_tickets_waiting` (a partial composite index on  `(family_id, created_at) WHERE status = 'waiting')`, and `ix_tickets_created_at`, the planner eliminated the sequential scan on families and used a `Bitmap Index Scan on ix_families_barangay_id` (taking 13.549 ms for the index lookup itself) alongside an `Index Scan`.
