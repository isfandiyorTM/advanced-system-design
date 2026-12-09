# P03 design notes

## Why design before code

Low-level design decides which classes the program has, what data each class keeps, which
methods it has, and which class calls which — before any code is typed. For example, it gives
the "do two stays share a night?" rule one home, `DateRange.overlaps()`, so the website and the
reception desk both call the same method instead of each keeping its own copy of the if-check.
A change in a diagram is cheap; the same change in finished code is expensive.
