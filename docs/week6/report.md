# Week 6 Report

## 1. Title details

| | |
| --- | --- |
| **App name** | ReliefQ |
| **Setting** | Relief goods distribution in a barangay |
| **Full Name** | Shasheenah Deeneille C. Lumasag |
| **Student ID** | 2023-0483 |
| **Section** | CS3B |
| **Date** | November 30, 2026 |
| **Pull request** |  https://github.com/shasheenahdeeneillelumasag/ccc181/pull/7 |

## 2. Plan

My plan lists the questions the app asks (and which kind of query answers each), the report my staff persona wants, and the REST endpoints with their requirement IDs.

- Full plan: [plan.md](plan.md)
- API documentation: [docs/api.md](../api.md)

**The report my staff persona (Rea) wants:** how many families received goods, left, or did not show up, per barangay, per day (FR-05, FR-06, FR-07, FR-10).

**API endpoints (8):** list barangays, change a barangay, call next, list tickets, create a ticket, read a ticket, change a ticket's status, and delete a ticket. While building I added `DELETE /tickets/{id}` and dropped `POST /barangays` and `GET /reports/daily`. Staff can already rename or switch off a barangay with `PATCH`, and the staff report stays a page in the web app.

## 3. Queries

### 1. Join: the staff dashboard

Shows who is waiting or called, with family name, household size and barangay, in one query instead of many. It also marks families who waited longer than average. **Serves:** FR-04, FR-09.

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

`SELECT` statements before: 9
![SELECT statements before (9 queries)](screenshots/select-before.png)

`SELECT` statements after: 4
![SELECT statements after (4 queries)](screenshots/select-after.png)

Row-count check: 5 rows, matching the 5 rows on `/staff`.

![Row-count check matching Staff dashboard](screenshots/select-matching.png)

### 2. Window function: position in line

Shows a family their number in line and how many are waiting in their barangay. `ROW_NUMBER` orders by `created_at, id`, so the id is the tiebreaker and positions never change between page loads. **Serves:** FR-02.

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

![My place](screenshots/my-place.png)

### 3. Report: daily summary (aggregate with FILTER, in a CTE)

How many families joined, received goods, did not show up, or left, per day. Days are counted in Philippine time. `100.0 * received / joined` avoids integer division. **Serves:** FR-05, FR-06, FR-07, FR-10.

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

![Daily Summary on Staff Reports page](screenshots/staff-daily.png)

### 4. Report: today by barangay (LEFT JOIN with GROUP BY)

Counts today's tickets for every barangay, including barangays with none. The date condition is in the `ON` clause of the last `LEFT JOIN`, so empty barangays stay in the result. **Serves:** FR-10.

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

![Today by barangay on Staff Reports page](screenshots/staff-today.png)

### 5. Scalar subquery: families who waited longer than average

The average wait is one value computed by a subquery, and each waiting ticket is compared against it. It is part of the dashboard query above. **Serves:** FR-04.

```sql
t.created_at < now() - (
    SELECT AVG(called_at - created_at)
    FROM tickets
    WHERE called_at IS NOT NULL
) AS waiting_long
```

![Waiting long on Staff Dashboard](screenshots/staff-waiting.png)

### 6. My persona's report: daily outcomes by barangay

For Rea: per barangay, per day, how many joined, received goods, did not show up, or left. **Serves:** FR-05, FR-06, FR-07, FR-10.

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

![Staff Reports page](screenshots/staff-barangay.png)

## 4. Correctness

Hand count for 2026-11-28, checked against what the queries returned:

| Query | Expected (by hand) | Actual | Match? |
| --- | --- | --- | --- |
| Daily summary, today | joined 5, received 2, no-show 0, left 1, 40.0% | joined 5, received 2, no-show 0, left 1, 40.0% | Yes |
| Today by barangay | Barangay Dalipuga 4, Barangay Hinaplanon 1, Barangay Tibanga 0 | Barangay Dalipuga 4, Barangay Hinaplanon 1, Barangay Tibanga 0 | Yes |

![Staff reports page on 2026-11-28, matching the hand count](screenshots/staff-reports.png)

The screenshot above was taken on 2026-11-28, when I did the hand count. The report-table screenshots in section 3 are cropped from the same page.

## 5. Concurrency

I ran the same query in two `psql` terminals, each inside a transaction.

**Test 1: `FOR UPDATE OF t`.** Terminal 1 locked ticket `#2` and kept its transaction open. Terminal 2 ran the same query and froze. It continued only after I typed `COMMIT;` in Terminal 1, and then it read the same ticket `#2`.

![FOR UPDATE test](screenshots/concurrency-for-update.png)

**Test 2: `FOR UPDATE OF t SKIP LOCKED`.** Terminal 1 locked ticket `#2` first. Terminal 2 ran the query right after, without waiting. PostgreSQL skipped the locked row and gave Terminal 2 the next waiting ticket, `#12`.

![SKIP LOCKED test](screenshots/concurrency-skip-locked.png)

**The race in ReliefQ.** If two staff press Call next at the same moment, they could call the same family. `call_next()` uses `FOR UPDATE OF tickets SKIP LOCKED`, so the second request takes the next household. If a family double-taps Join, a partial unique index on `tickets(family_id)` for `waiting` and `called` rows blocks a second active ticket. Both are prevented in PostgreSQL, not only in Python. 

Details: [concurrency.md](concurrency.md).

## 6. Performance

**Before the indexes:** the plan used a `Parallel Seq Scan on families`, discarding 133,624 non-matching rows.

![Before adding indexes](screenshots/performance-before.png)

**After the indexes:** the migration added `ix_families_barangay_id`, `ix_tickets_waiting` (a partial index on `(family_id, created_at) WHERE status = 'waiting'`) and `ix_tickets_created_at`. The plan now uses a `Bitmap Index Scan on ix_families_barangay_id`, which took 13.549 ms for the lookup itself.

![After adding indexes](screenshots/performance-after.png)

**What changed:** the query now uses the index `ix_families_barangay_id` instead of reading every row in `families`, but it was not faster: 360.845 ms after, against 79.711 ms before. Barangay 2 has 66,421 of the 200,000 families, about a third of the table, so the index saves little work. The slowest step after the index was reading `tickets` (about 202 ms), which the new index does not change, and the "before" run also used a parallel worker. Times can vary between runs (for example, because of the cache), so this is a rough comparison. In short, this index helps when a query matches only a few rows, not when it matches a third of the table.

Details: [performance.md](performance.md).

## 7. API

| Method and path | Purpose | Success | Errors |
| --- | --- | --- | --- |
| `GET /api/v1/barangays` | List active barangays and their time slots | 200 | 405 |
| `PATCH /api/v1/barangays/{id}` | Rename a barangay, change its time slot, or switch it on/off | 200 | 400, 404, 422 |
| `POST /api/v1/barangays/{id}/call-next` | Call the oldest waiting ticket for a barangay | 200 | 404, 409 |
| `GET /api/v1/tickets?status=waiting&barangay_id=1` | List tickets, filtered and paged | 200 | 400 |
| `POST /api/v1/tickets` | A family joins the queue | 201 | 400, 409, 422 |
| `GET /api/v1/tickets/{id}` | One ticket with its position in line | 200 | 404 |
| `PATCH /api/v1/tickets/{id}` | Change status | 200 | 404, 409, 422 |
| `DELETE /api/v1/tickets/{id}` | Delete a ticket (not allowed once `received`) | 204 | 404, 409 |

**A success response** (`POST /api/v1/tickets`, 201 Created):

![Success response](screenshots/postman-success.png)

**An error response** (`POST /api/v1/tickets` with bad values, 422):

![Error response](screenshots/postman-error.png)

## 8. Tests

I exported the Postman collection and committed it as [ReliefQ_API.postman_collection.json](ReliefQ_API.postman_collection.json). It has a success and a failure request for every endpoint, and each request tests the status code and the response body. In the Collection Runner, all 67 tests passed and none failed.

![Postman Collection Runner results](screenshots/postman-runner.png)

## 9. Reflection

The hardest part for me was setting up Postman, especially deciding what to put in the collection. I had to work out which requests should succeed and which should fail for each endpoint, and put them in an order where the ticket id from one request could be used by the next.

One thing I would change in my API before my Flutter app uses it is the ticket list (`GET /api/v1/tickets`). It works out each ticket's place in line with a separate query, so a page of 100 tickets runs 100 extra queries. A phone app that refreshes often would make the server slow. I would calculate all the positions in one query, or return `position` only from `GET /api/v1/tickets/{id}`.

## 10. Declaration

I used Claude while working on this week's activity. I used it to help me plan the steps, check my grammar, and explain what each part of the instructions meant and what I needed to do. It also explained parts I didn't understand, and helped me fix bugs and errors. It helped me organise the Postman collection and its test scripts. I ran and tested everything myself.
