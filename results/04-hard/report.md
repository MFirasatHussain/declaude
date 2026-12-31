| Setting | Passed | Every run passed | Typical time | Model calls |
|---|---|---|---|---|
| native | 4 of 16 (25%) | 2 of 8 tasks | 5.3 s | 4.9 |
| v3 | 6 of 16 (38%) | 2 of 8 tasks | 5.0 s | 3.9 |
| v3+prefetch | 7 of 16 (44%) | 3 of 8 tasks | 5.1 s | 4.2 |

| Task | native | v3 | v3+prefetch |
|---|---|---|---|
| x-gym-week | 0/2 | 0/2 | 0/2 |
| x-if-free | 0/2 | 0/2 | 1/2 |
| x-trip-left | 0/2 | 0/2 | 0/2 |
| x-edge | 2/2 | 1/2 | 2/2 |
| x-top3 | 2/2 | 0/2 | 0/2 |
| x-rent-job | 0/2 | 1/2 | 0/2 |
| x-todo-cal | 0/2 | 2/2 | 2/2 |
| x-seat | 0/2 | 2/2 | 2/2 |
