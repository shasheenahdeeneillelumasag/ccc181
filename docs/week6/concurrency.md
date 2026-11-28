# Week 6: Concurrency & Transaction Safety

## Two-Terminal `psql` Test

When I ran the first test in two terminals using `FOR UPDATE OF t`, Terminal 1 grabbed ticket `#2` and kept its transaction open (`reliefq=*#`). As soon as Terminal 2 ran the exact same query, it froze and had to wait because Terminal 1 was still holding the lock on that row. Terminal 2 only continued after I typed `COMMIT;` in Terminal 1, and when it finally unblocked, it ended up reading that exact same ticket `#2`.

![FOR UPDATE test](screenshots/concurrency-for-update.png)

Next, I ran the same test in both terminals using `FOR UPDATE OF t SKIP LOCKED`. Terminal 1 locked ticket `#2` first, just like before. However, when Terminal 2 ran the query right after without waiting for Terminal 1 to commit, PostgreSQL simply skipped over the locked row (`#2`) and immediately gave Terminal 2 the next waiting ticket (`#12`).

![SKIP LOCKED test](screenshots/concurrency-skip-locked.png)

## Race Condition in ReliefQ

In ReliefQ, a race condition happens if two family members submit the join form at the exact same second or double-tap submit, creating two active tickets for one household, or if two staff click Call next simultaneously and call the same family. ReliefQ prevents both in PostgreSQL: a partial unique index on tickets(`family_id`) for `waiting` and `called` rows blocks duplicate active tickets, while `FOR UPDATE OF tickets SKIP LOCKED` in `call_next()` makes concurrent staff requests skip locked rows and call the next household in line.
