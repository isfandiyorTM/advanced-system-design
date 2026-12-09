# Capacity estimate: hotel booking app

These are estimates from assumptions, not measurements. P08 measures the real app.
Every number can be re-calculated with `python tools/capacity.py`.

## Assumptions
| Assumption | Value | Reason |
|---|---|---|
| Visitors per day | 1,440 | the booking page today: about one visitor a minute |
| Searches per visitor | 20 | guests try several dates |
| Bookings per day | 20 | 40 rooms, most stays are two nights |
| Peak factor | 10 | Friday evenings and holiday sales |
| Queries per search | 40 | `find_free_rooms` asks once per room |

## Results
| Number | Calculation | Result |
|---|---|---|
| Searches, average | 1,440 × 20 = 28,800 a day; 28,800 ÷ 86,400 s | 0.33 per second |
| Searches, peak | 0.33 × 10 | 3.33 per second = 200 a minute (S1) |
| Database queries, peak | 3.33 × 40 rooms | 133 per second |
| Storage | 20 × 365 × 600 bytes | 4.38 MB a year |
| Bandwidth, peak | 3.33 × 2 KB search answers; 0.17 visitors/s × 2 MB photos | search 6.67 KB/s, photos 333 KB/s |

What this tells me: the load is small, and almost all of it is **searches** (1,440 searches for
every booking). That is why P08 caches the search, not the bookings. The peak, 200 searches a
minute, is exactly the situation of quality scenario S1.

## To measure later
- p95 of 1,000 searches for 12–14 Nov, target ≤ 1 s (S1): P08.
- Database queries per search (GET /stats): P08.
