# ReliefQ API Documentation

Base URL: `http://127.0.0.1:5000/api/v1`

## Endpoints

| Method and path | Purpose | Success | Errors | Requirement |
| --- | --- | --- | --- | --- |
| `GET /api/v1/barangays` | List active barangays and their time slots | 200 | 405 | FR-01 |
| `PATCH /api/v1/barangays/{id}` | Rename a barangay, change its time slot, or switch it on/off | 200 | 400, 404, 422 | FR-08 |
| `POST /api/v1/barangays/{id}/call-next` | Call the oldest waiting ticket for a barangay | 200 | 404, 409 | FR-04 |
| `GET /api/v1/tickets?status=waiting&barangay_id=1` | List tickets, filtered and paged | 200 | 400 | FR-09 |
| `POST /api/v1/tickets` | A family joins the queue | 201 | 400, 409, 422 | FR-01 |
| `GET /api/v1/tickets/{id}` | One ticket with its position in line | 200 | 404 | FR-02 |
| `PATCH /api/v1/tickets/{id}` | Change status (`called`, `received`, `no-show`, `left`, `waiting`) | 200 | 404, 409, 422 | FR-04, FR-05, FR-06 |
| `DELETE /api/v1/tickets/{id}` | Delete a ticket (not allowed once `received`) | 204 | 404, 409 | FR-06, FR-07 |

---

### GET /api/v1/barangays

List all active barangays and their distribution time slots, ordered by `slot_time` and then `name`.

**Parameters:** none

**200 OK**

```json
[
  {
    "active": true,
    "id": 1,
    "name": "Barangay Tibanga",
    "slot_time": "08:00"
  },
  {
    "active": true,
    "id": 2,
    "name": "Barangay Dalipuga",
    "slot_time": "09:00"
  },
  {
    "active": true,
    "id": 3,
    "name": "Barangay Hinaplanon",
    "slot_time": "10:00"
  }
]
```

**405 Method Not Allowed** (`DELETE /api/v1/barangays`)

```json
{
  "status": 405,
  "title": "Method Not Allowed"
}
```

---

### PATCH /api/v1/barangays/{id}

Update a barangay. Send any of `name` (up to 60 characters, must be unique, case-insensitive), `slot_time` (`HH:MM`, 24-hour), or `active` (`true` or `false`). Fields you leave out are not changed.

**Path parameters:** `id` (integer)

**Body** (`PATCH /api/v1/barangays/1`)

```json
{ "slot_time": "08:00" }
```

**200 OK**

```json
{
  "active": true,
  "id": 1,
  "name": "Barangay Tibanga",
  "slot_time": "08:00"
}
```

**422 Unprocessable** (body `{ "slot_time": "25:99", "active": "yes" }`)

```json
{
  "errors": {
    "active": "Must be true or false.",
    "slot_time": "Must be HH:MM (24-hour format)."
  },
  "status": 422,
  "title": "Invalid barangay."
}
```

**400 Bad Request** (empty body `{}` or not a JSON object)

```json
{
  "status": 400,
  "title": "Body must be a non-empty JSON object."
}
```

**404 Not Found** (`PATCH /api/v1/barangays/999999999`)

```json
{
  "status": 404,
  "title": "Not Found"
}
```

---

### POST /api/v1/barangays/{id}/call-next

Call the oldest `waiting` ticket for the barangay. Its status becomes `called` and `called_at` is set. There is no request body.

**Path parameters:** `id` (integer)

**200 OK** (`POST /api/v1/barangays/1/call-next`)

```json
{
  "barangay": "Barangay Tibanga",
  "barangay_id": 1,
  "called_at": "2026-11-29T17:48:04.583911+00:00",
  "created_at": "2026-11-29T17:48:03.616460+00:00",
  "family_id": 9,
  "head_name": "Postman Family 1795974483572",
  "household_size": 4,
  "id": 11,
  "in_line": null,
  "position": null,
  "status": "called"
}
```

**404 Not Found** (`POST /api/v1/barangays/999999999/call-next`)

```json
{
  "status": 404,
  "title": "Not Found"
}
```

**409 Conflict** (nobody is waiting for this barangay)

```json
{
  "status": 409,
  "title": "No one is waiting for this barangay."
}
```

---

### GET /api/v1/tickets

List tickets, oldest first.

**Query parameters**

| Name | Default | Notes |
| --- | --- | --- |
| `status` | `waiting` | One of `waiting`, `called`, `received`, `no-show`, `left` |
| `barangay_id` | none | Integer. Only tickets from that barangay |
| `limit` | `20` | Between 1 and 100 |
| `offset` | `0` | 0 or more |

**200 OK** (`GET /api/v1/tickets?status=waiting&barangay_id=1&limit=100`)

```json
{
  "items": [
    {
      "barangay": "Barangay Tibanga",
      "barangay_id": 1,
      "called_at": null,
      "created_at": "2026-11-29T17:48:03.616460+00:00",
      "family_id": 9,
      "head_name": "Postman Family 1795974483572",
      "household_size": 4,
      "id": 11,
      "in_line": 1,
      "position": 1,
      "status": "waiting"
    }
  ],
  "limit": 100,
  "offset": 0,
  "total": 1
}
```

`total` counts every match, not just the current page.

**400 Bad Request** (`GET /api/v1/tickets?status=unknown`)

```json
{
  "status": 400,
  "title": "Unknown status 'unknown'."
}
```

---

### POST /api/v1/tickets

A family joins the queue.

If a family with the same `head_name` (ignoring case and extra spaces) already exists in that barangay, it is reused and its `household_size` is updated. Names are saved in Title Case.

**Body**

| Field | Rules |
| --- | --- |
| `head_name` | Required string, up to 100 characters |
| `household_size` | Required integer, at least 1 |
| `barangay_id` | Required integer for an active barangay |

```json
{ "head_name": "Postman Family 1795974483572", "household_size": 4, "barangay_id": 1 }
```

**201 Created** · `Location: /api/v1/tickets/11`

```json
{
  "barangay": "Barangay Tibanga",
  "barangay_id": 1,
  "called_at": null,
  "created_at": "2026-11-29T17:48:03.616460+00:00",
  "family_id": 9,
  "head_name": "Postman Family 1795974483572",
  "household_size": 4,
  "id": 11,
  "in_line": 1,
  "position": 1,
  "status": "waiting"
}
```

**422 Unprocessable** (body `{ "head_name": "", "household_size": 0, "barangay_id": 999999999 }`)

```json
{
  "errors": {
    "barangay_id": "No such active barangay.",
    "head_name": "Required, up to 100 characters.",
    "household_size": "Required integer of at least 1."
  },
  "status": 422,
  "title": "Invalid ticket."
}
```

**409 Conflict** (the family already has a `waiting` or `called` ticket; same body sent twice)

```json
{
  "status": 409,
  "title": "This family already has an open ticket in the queue."
}
```

The same 409 status is returned with the title `"This family has already received relief goods."` if the family's ticket is already `received`.

**400 Bad Request** (body missing or not a JSON object)

```json
{
  "status": 400,
  "title": "Body must be a JSON object."
}
```

---

### GET /api/v1/tickets/{id}

Fetch one ticket with its current `position` and `in_line` (`null` when the ticket is not `waiting`).

**Path parameters:** `id` (integer)

**200 OK** (`GET /api/v1/tickets/11`)

```json
{
  "barangay": "Barangay Tibanga",
  "barangay_id": 1,
  "called_at": null,
  "created_at": "2026-11-29T17:48:03.616460+00:00",
  "family_id": 9,
  "head_name": "Postman Family 1795974483572",
  "household_size": 4,
  "id": 11,
  "in_line": 1,
  "position": 1,
  "status": "waiting"
}
```

**404 Not Found** (`GET /api/v1/tickets/999999999`)

```json
{
  "status": 404,
  "title": "Not Found"
}
```

---

### PATCH /api/v1/tickets/{id}

Change a ticket's status. Allowed changes:

| From | To |
| --- | --- |
| `waiting` | `called`, `left`, `no-show` |
| `called` | `received`, `no-show`, `left`, `waiting` |
| `received`, `no-show`, `left` | none (final) |

A family can only have one `received` ticket.

**Path parameters:** `id` (integer)

**Body** (`PATCH /api/v1/tickets/11`)

```json
{ "status": "received" }
```

**200 OK**

```json
{
  "barangay": "Barangay Tibanga",
  "barangay_id": 1,
  "called_at": "2026-11-29T17:48:04.583911+00:00",
  "created_at": "2026-11-29T17:48:03.616460+00:00",
  "family_id": 9,
  "head_name": "Postman Family 1795974483572",
  "household_size": 4,
  "id": 11,
  "in_line": null,
  "position": null,
  "status": "received"
}
```

**409 Conflict** (change not allowed; body `{ "status": "waiting" }` on a `received` ticket)

```json
{
  "status": 409,
  "title": "Cannot go from received to waiting."
}
```

**422 Unprocessable** (`status` missing or not a valid value; body `{ "status": "bogus" }`)

```json
{
  "errors": {
    "status": "Must be one of ['called', 'left', 'no-show', 'received', 'waiting']."
  },
  "status": 422,
  "title": "Invalid change."
}
```

**404 Not Found** (no ticket with that id)

```json
{
  "status": 404,
  "title": "Not Found"
}
```

---

### DELETE /api/v1/tickets/{id}

Permanently delete a ticket. A `received` ticket cannot be deleted, so a family that already got relief goods cannot join the queue again.

**Path parameters:** `id` (integer)

**204 No Content** (`DELETE /api/v1/tickets/12`, a ticket with status `left`)

*(Empty response body)*

**409 Conflict** (`DELETE /api/v1/tickets/11`, the ticket is `received`)

```json
{
  "status": 409,
  "title": "A received ticket cannot be deleted."
}
```

**404 Not Found** (also returned when you delete the same ticket twice)

```json
{
  "status": 404,
  "title": "Not Found"
}
```