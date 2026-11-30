# Week 6 Queries

## Part 2: Joins: the staff dashboard in one query

- **`SELECT` statements before:** 9
- **`SELECT` statements after:** 4
- **Row-count check:** 5 (matches the 5 rows displayed on `/staff`)

```sql
SELECT t.id,
       f.head_name      AS person,
       f.household_size AS household_size,
       b.name           AS service,
       b.slot_time      AS slot_time,
       t.status,
       t.created_at,
       t.created_at < now() - (
           SELECT AVG(called_at - created_at)
           FROM tickets
           WHERE called_at IS NOT NULL
       ) AS waiting_long
FROM tickets t
JOIN families f  ON f.id = t.family_id
JOIN barangays b ON b.id = f.barangay_id
WHERE t.status IN ('waiting', 'called')
  AND (CAST(:service_id AS integer) IS NULL OR f.barangay_id = :service_id)
ORDER BY t.created_at, t.id;
```

---

## Part 3: Window function: position in line

```sql
WITH line AS (
    SELECT t.id,
           ROW_NUMBER() OVER (PARTITION BY f.barangay_id ORDER BY t.created_at, t.id) AS position,
           COUNT(*)     OVER (PARTITION BY f.barangay_id)                            AS in_line
    FROM tickets t
    JOIN families f ON f.id = t.family_id
    WHERE t.status = 'waiting'
)
SELECT position, in_line FROM line WHERE id = :ticket_id;
```

---

## Part 4: Reports: aggregates, a CTE and a subquery

### 4a. Daily summary (`DAILY_SUMMARY`)

```sql
WITH daily AS (
    SELECT (created_at AT TIME ZONE 'Asia/Manila')::date AS day,
           COUNT(*)                                     AS joined,
           COUNT(*) FILTER (WHERE status = 'received')  AS received,
           COUNT(*) FILTER (WHERE status = 'no-show')   AS no_show,
           COUNT(*) FILTER (WHERE status = 'left')      AS left_queue
    FROM tickets
    GROUP BY 1
)
SELECT day, joined, received, no_show, left_queue,
       ROUND(100.0 * received / joined, 1) AS received_pct
FROM daily
ORDER BY day DESC
LIMIT 7;
```

### 4b. Today by barangay (`SERVICES_TODAY`)

```sql
SELECT b.name,
       COUNT(t.id) AS tickets,
       AVG(t.called_at - t.created_at) AS avg_wait
FROM barangays b
LEFT JOIN families f ON f.barangay_id = b.id
LEFT JOIN tickets t
       ON t.family_id = f.id
      AND (t.created_at AT TIME ZONE 'Asia/Manila')::date
          = (now() AT TIME ZONE 'Asia/Manila')::date
GROUP BY b.name
ORDER BY tickets DESC, b.name;
```

### 4c. Scalar subquery (`waiting_long`)

```sql
t.created_at < now() - (
    SELECT AVG(called_at - created_at)
    FROM tickets
    WHERE called_at IS NOT NULL
) AS waiting_long
```

### 4d. Staff persona report: daily outcomes by barangay (`BARANGAY_DAILY_REPORT`)

```sql
WITH by_barangay_day AS (
    SELECT (t.created_at AT TIME ZONE 'Asia/Manila')::date AS day,
           b.name                                          AS barangay,
           COUNT(*)                                        AS joined,
           COUNT(*) FILTER (WHERE t.status = 'received')   AS received,
           COUNT(*) FILTER (WHERE t.status = 'no-show')    AS no_show,
           COUNT(*) FILTER (WHERE t.status = 'left')       AS left_queue
    FROM tickets t
    JOIN families f  ON f.id = t.family_id
    JOIN barangays b ON b.id = f.barangay_id
    GROUP BY 1, b.name
)
SELECT day, barangay, joined, received, no_show, left_queue,
       ROUND(100.0 * received / joined, 1) AS received_pct
FROM by_barangay_day
ORDER BY day DESC, barangay
LIMIT 21;
```

### 4e. Expected vs. Actual Hand-Count Check (2026-11-28)

| Query | Expected (by hand) | Actual | Match? |
| --- | --- | --- | --- |
| Daily summary, today | joined 5, received 2, no-show 0, left 1, 40.0% | joined 5, received 2, no-show 0, left 1, 40.0% | Yes |
| Today by barangay | Barangay Dalipuga 4, Barangay Hinaplanon 1, Barangay Tibanga 0 | Barangay Dalipuga 4, Barangay Hinaplanon 1, Barangay Tibanga 0 | Yes |
