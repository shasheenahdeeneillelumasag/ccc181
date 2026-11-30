# Week 6 Demo Plan: ReliefQ

**Initial presentation:** Wednesday, December 2.
**Final demonstration:** Wednesday, December 16.

## 7-minute plan

| Time | Part | What I will show |
| --- | --- | --- |
| 1 min | **Problem** | Setting: relief goods distribution in a barangay. Personas: Swaegg (a family who waits) and Rea (barangay staff). Problem: families stand in line for hours, cannot tell when they can go home, and are afraid of being skipped. MVP: a family joins and sees their place, staff call the next family and mark who received goods, so nobody gets goods twice. |
| 2 min | **User flow** | On a phone-width browser, open `/join` and join the queue for Barangay Tibanga. Land on My place (`/queue/<id>`) and point out the position and how many are in line. Switch to `/staff`, press Call next, then mark the family received. Back on My place, the status changes by itself without a reload. |
| 1 min | **Data** | The ERD (`barangays`, `families`, `tickets`). In `psql`, `SELECT id, family_id, status FROM tickets ORDER BY id DESC LIMIT 5;` to show the ticket I just created. Then open `/staff/reports` to show the daily summary, today by barangay, and the daily outcomes report. |
| 2 min | **API** | Run the **ReliefQ API** collection in the Postman Collection Runner: 67 tests, all passing. Then send one request that must fail: `POST /api/v1/tickets` with `{ "head_name": "", "household_size": 0, "barangay_id": 999 }`. Expect **422** with a message for each bad field. |
| 1 min | **Code** | `call_next()` in `queries.py`: it selects the oldest waiting ticket for a barangay with `FOR UPDATE OF tickets SKIP LOCKED`, then sets it to `called`. I explain why two staff cannot call the same family. |

## Failure plan

- **Before my turn:** run `docker compose up -d`, then `flask --app app db upgrade` and `flask --app app seed`. Start the app with `flask --app app run --debug`. Open `/join`, `/staff`, `/staff/reports`, Postman, and `psql` in separate tabs. Check that I have at least one waiting family so Call next works.
- **If the network or Docker fails:** show the screenshots in `docs/week6/screenshots/`: ERD, Reports page, Postman Collection Runner results, the two-terminal concurrency test, and the before and after `EXPLAIN ANALYZE` plans.
- **If a Postman request fails live:** show the saved Runner screenshot, then explain the failing request from `docs/api.md`.
- **If the family I create already exists:** use a new name, because a family with an open or received ticket gets a 409 or an error on the form.

## Questions I am likely to get

**Data: Why these tables and keys? What happens on delete?**
A barangay has many families, and a family has many tickets (one-to-many each way). `tickets.family_id` and `families.barangay_id` are foreign keys with `ON DELETE RESTRICT`, so a barangay with families, or a family with tickets, cannot be deleted by accident. Normal removal is soft: leaving sets the ticket status to `left`, and the row stays for reports. Through the API, deleting a ticket removes the row, except a `received` ticket, which returns 409 so a family cannot receive goods twice.

**Queries: Walk me through this join. Where is your index used?**
The staff dashboard joins `tickets` to `families` on `family_id`, and `families` to `barangays` on `barangay_id`. It keeps tickets that are waiting or called, and sorts by `created_at, id`. A subquery computes the average wait so the page can flag families who waited longer than average. After I added `ix_families_barangay_id`, the plan uses a Bitmap Index Scan on it instead of a sequential scan on `families`. For barangay 2 the total time was not lower (360.845 ms against 79.711 ms), because that barangay holds about a third of my 200,000 test families, so an index saves little. An index helps most when the query matches few rows.

**Concurrency: What if two users do this at the same moment?**
If two staff press Call next together, `FOR UPDATE SKIP LOCKED` makes the second request skip the locked row and take the next waiting family. I tested this in two `psql` terminals: without `SKIP LOCKED` the second terminal waited and read the same ticket, and with it, it got the next one. If a family double-taps Join, a partial unique index on `tickets(family_id)` for `waiting` and `called` rows stops a second open ticket.

**API design: Why this status code? Why PATCH and not PUT?**
201 means a ticket was created and comes with a `Location` header. 204 means a delete worked with nothing to return. 404 means the id does not exist. 409 means the request is valid but the ticket's current state does not allow it, such as received to waiting. 422 means the body failed validation, and the response names each field. PATCH changes part of a resource, here only the `status`, while PUT would replace the whole ticket.

**Validation: What stops bad data if someone skips your form?**
The server checks every value, so sending a bad body straight to the API returns 422. The database checks again: `CHECK` constraints on `household_size >= 1`, on the ticket `status` list, and on `called_at >= created_at`, plus the unique indexes. The browser form is only the first check, because anyone can bypass it.

**Process: Show the issue, branch and pull request for this feature.**
Show the Week 6 issue, the `feature/week6-api` branch with its commits, and the pull request into `main` with `Closes #<issue number>`, the Reports screenshot, and the Postman Runner results. After the merge, I tagged it `week6`.
