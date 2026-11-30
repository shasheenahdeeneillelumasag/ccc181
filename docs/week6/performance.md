# Week 6: Indexes and Explain Analyze

## Before Adding Indexes

![Before adding indexs](screenshots/performance-before.png)

## After Adding Indexes

![After adding indexs](screenshots/performance-after.png)

## Comparison

| | Before | After |
| --- | --- | --- |
| Scan on `families` | Parallel Seq Scan (133,624 rows removed) | Bitmap Index Scan on `ix_families_barangay_id` (13.549 ms) |
| Execution time | 79.711 ms | 360.845 ms |

The query now uses the index `ix_families_barangay_id` instead of reading every row in `families`, but it was not faster: 360.845 ms after, against 79.711 ms before. Barangay 2 has 66,421 of the 200,000 families, about a third of the table, so the index saves little work. The slowest step after the index was reading `tickets` (about 202 ms), which the new index does not change, and the "before" run also used a parallel worker. Times can vary between runs (for example, because of the cache). In short, this index helps when a query matches only a few rows, not when it matches a third of the table.
