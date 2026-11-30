# Week 6 Plan

## 1a. The questions my app asks

| Question | Who asks | Requirement | Kind of query |
| --- | --- | --- | --- |
| Who is waiting or called, with their family name, household size, and barangay? | Staff (persona: Rea) | FR-04, FR-09 | JOIN of three tables |
| What number am I in line, out of how many families? | Person waiting (Swaegg) | FR-02 | Window function |
| How many families joined, received goods, left before getting served, or did not show up, each day in each barangay? | Staff (Rea) | FR-05, FR-06, FR-07, FR-10 | Aggregate with FILTER, in a CTE |
| Which barangays had tickets today, including ones with none? | Staff (Rea) | FR-10 | LEFT JOIN with GROUP BY |
| Who has waited longer than average? | Staff (Rea) | FR-04 | Scalar subquery |

**The report my staff persona wants** (from my Week 4 reflection): how many families received goods, left, or did not show up, per barangay, per day (FR-05, FR-06, FR-07, FR-10).

## 1b. My API endpoints

| Method and path | Purpose | Success | Errors | Requirement |
| --- | --- | --- | --- | --- |
| `GET /api/v1/barangays` | List active barangays and their time slots | 200 | 405 | FR-01 |
| `DELETE /api/v1/tickets/{id}` | Delete a ticket (not allowed once received) | 204 | 404, 409 | FR-06, FR-07 |
| `PATCH /api/v1/barangays/{id}` | Rename a barangay, change its time slot, or switch it on/off | 200 | 400, 404, 422 | FR-08 |
| `GET /api/v1/tickets?status=waiting&barangay_id=1` | List tickets, filtered and paged | 200 | 400 | FR-09 |
| `POST /api/v1/tickets` | A family joins the queue | 201 | 400, 409, 422 | FR-01 |
| `GET /api/v1/tickets/{id}` | One ticket with its position in line | 200 | 404 | FR-02 |
| `PATCH /api/v1/tickets/{id}` | Change status (called, received, no-show, left) | 200 | 404, 409, 422 | FR-04, FR-05, FR-06 |
| `POST /api/v1/barangays/{id}/call-next` | Call the oldest waiting ticket for a barangay | 200 | 404, 409 | FR-04 |

**Changes while building:** added `DELETE /tickets/{id}`. Dropped `POST /barangays` (`PATCH` already lets staff rename or switch off a barangay) and `GET /reports/daily`.
