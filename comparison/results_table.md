| Setup | Runs | Checks passed | Fully correct runs | Runs with a visible major fault | Revision rounds | Cost per run | Time per run |
|---|---|---|---|---|---|---|---|
| Full system | 18 | 100.0% | 18 of 18 | 2 of 18 | 1.9 | $0.0074 | 56 s |
| No vision model | 18 | 100.0% | 18 of 18 | 2 of 18 | 1.2 | $0.0047 | 37 s |
| One model, no supervisor | 18 | 100.0% | 18 of 18 | 1 of 18 | 1.0 | $0.0073 | 29 s |

Fully correct runs per prompt (of three):

| Prompt | Full system | No vision model | One model, no supervisor |
|---|---|---|---|
| 1 | 3, $0.0010 | 3, $0.0006 | 3, $0.0028 |
| 2 | 3, $0.0106 | 3, $0.0107 | 3, $0.0095 |
| 3 | 3, $0.0013 | 3, $0.0009 | 3, $0.0030 |
| 4 | 3, $0.0056 | 3, $0.0054 | 3, $0.0095 |
| 5 | 3, $0.0055 | 3, $0.0037 | 3, $0.0085 |
| 6 | 3, $0.0201 | 3, $0.0068 | 3, $0.0104 |
