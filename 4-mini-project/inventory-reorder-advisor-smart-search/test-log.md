# Test Log

| # | Test input | Expected result | Result (pass / fail) | Notes |
|---|---|---|---|---|
| 1 | Valid sample CSV (data/inventory.csv) | Preview and reorder table shown | Not yet run | |
| 2 | Empty CSV | Error message | Not yet run | |
| 3 | CSV missing lead_time_days | Error naming the column | Not yet run | |
| 4 | Non-numeric stock_on_hand | Row excluded, warning shown | Not yet run | |
| 5 | Zero average sales (SKU-E001) | "No sales", not flagged | Not yet run | |
| 6 | Negative stock (SKU-E002) | Row excluded, warning shown | Not yet run | |
| 7 | Stock well above lead-time need | Not flagged, green | Not yet run | |
| 8 | Stock just below lead time | Flagged, red | Not yet run | |
| 9 | Supplier with several flagged items | One email with all its items | Not yet run | |
| 10 | Email numbers vs pandas values | Exact match | Not yet run | |
| 11 | No flagged items | Info message, no emails | Not yet run | |
| 12 | Invalid API key | Clear error, table still shown | Not yet run | |
| 13 | Invalid AI JSON | Email excluded, failure reported | Not yet run | |
| 14 | Supplier isolation | No other supplier named in an email | Not yet run | |

## Prompt improvement

- Change made: [describe]
- Before: [results]
- After: [results]
- Did it help: [honest answer]
