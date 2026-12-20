# Advanced Software Design and Architecture — practices

My practice work for the course *Advanced Software Design and Architecture*
(Pearson BTEC Level 6, Unit 3), following the course site's practices from P01 on.

I work alone and use **Python** for all code.

## What is where

| Folder | What it holds |
|---|---|
| `Practice/` | My written answers for each practice (`P01.md`, `P02.md`, …) — what I did, what I observed, and why |
| `Practice/P02-lab/` | The P02 operating-system lab: a parent process that starts a child process |
| `hotel-booking/` | The hotel booking app. It is one project that grows from P03 to P12; a git tag `pNN-done` marks how it looked at the end of each practice |

## The practices

| # | Practice | Where |
|---|---|---|
| P01 | Course introduction and the ticket-booking project | `Practice/P01.md` |
| P02 | OS introduction, kernels and process lifecycle | `Practice/P02.md`, `Practice/P02-lab/` |
| P03 | Hotel booking app: requirements, UML, first code, the race | `Practice/P03.md`, `hotel-booking/` |
| P04 | Refactoring with tests and SOLID: protocols, modules, rule R6, SMS | `Practice/P04.md`, `hotel-booking/` (tag `p04-done`) |
| P05 | Bounded contexts: quality scenarios, words, rule owners, context map | `Practice/P05.md`, `hotel-booking/docs/` (tag `p05-done`) |
| P06 | Modular monolith: four modules, import-linter border checks, ADR-001 | `Practice/P06.md`, `hotel-booking/` (tag `p06-done`) |
| P07 | Capacity estimate, OpenAPI contract, FastAPI web app, PostgreSQL stores | `Practice/P07.md`, `hotel-booking/` (tag `p07-done`) |
| P08 | Measure the search, Redis cache-aside, stale result, invalidation, ADR-002 | `Practice/P08.md`, `hotel-booking/` (tag `p08-done`) |
| P09 | The double booking: reproduced, traced, four repairs measured, exclusion constraint, ADR-003 | `Practice/P09.md`, `hotel-booking/` (tag `p09-done`) |
| P10 | Email out of the request: queue + worker, bound, backpressure, drain on shutdown, ADR-004 | `Practice/P10.md`, `hotel-booking/` (tag `p10-done`) |
| P11 | Safe retry: Idempotency-Key in one transaction, 422 for reuse, backoff + jitter + deadline, ADR-005 | `Practice/P11.md`, `hotel-booking/` (tag `p11-done`) |
| P12 | Read replica: streaming copy, lag measured, read-your-writes cookie, sync vs async tested, ADR-006 | `Practice/P12.md`, `hotel-booking/` (tag `p12-done`) |
| P12b | Two databases, one booking: two-phase commit, its cost, the coordinator killed, ADR-007 | `Practice/P12b.md`, `hotel-booking/` (tag `p12b-done`) |

Each `Practice/PNN.md` ends with **"How to explain this to the teacher"**.

**How the work was run:** Python 3.14 on Windows 11; PostgreSQL 18 and Redis 8 in Docker Desktop. P07's
first checks used a local PostgreSQL 18.4 set up the same way, before Docker was installed, and were
re-run on Docker afterwards (noted in `hotel-booking/docs/design-notes.md`).
