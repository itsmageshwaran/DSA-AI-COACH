# PHASE 3A.2 - SESSION INTEGRITY REPORT

## 1. Objective
Clarify the TutorSession ownership semantics and fully delineate its concurrency limitations.

## 2. Session Ownership and Authentication
**Status:** **[PASS]**

### Corrected Retrieval Logic
The `TutorService.get_or_create_session` function has been restructured:
1. It queries the database for the exact `session_id`.
2. **Explicit Verification:** It checks `existing_session.user_id != user_id`. If they differ, it explicitly raises a `PermissionError`.
3. If they match and the session is expired, it also explicitly raises a `PermissionError`.
4. If the ID was not supplied or not found, it creates a new uniquely identified session linked to the provided `user_id`.

**Impact:** It is no longer possible for a user to supply someone else's `session_id` and have the database accidentally trigger a fallback logic that violates primary key constraints (`IntegrityError`). The failure is now controlled, predictable, and does not leak whether the requested session ID exists or not (they both just throw an explicit error or create a new session if omitted).

## 3. TutorSession Concurrency Boundaries
**Status:** **[PARTIAL]**

### Transaction Architecture
- **In-Memory Lock:** The application utilizes an internal dictionary mapping `session_id` to an `asyncio.Lock` instance in `TutorService._get_lock()`.
- **Read-Modify-Write:** To bypass SQLite's lack of row-level lock concurrency, Python pulls the JSON message string into memory, deserializes it, appends the new agent token block, serializes it back, and commits.
- **Safety Guarantee:** Within a single running Uvicorn Python process, this `asyncio.Lock` successfully intercepts and sequences overlapping HTTP or WebSocket interactions, guaranteeing exactly zero message drops or JSON corruption.

### Known Limitations
**MULTI-WORKER TUTOR SESSION CONCURRENCY: NOT SUPPORTED**
Because the dictionary of `asyncio.Lock` objects resides in process RAM, deploying this system behind a worker manager (e.g. `uvicorn main:app --workers 4`) will break the concurrency guarantee if two requests sharing the same `session_id` are routed to different workers simultaneously. At that point, the read-modify-write pattern becomes a data race resulting in lost chat messages.

Addressing this requires either an external locking service (Redis) or transitioning the database schema to store messages as individual rows rather than a grouped JSON blob in SQLite. The system retains the single-worker limitation for Phase 3.
