# Evaluation results

- Article cases passed: 13 of 15
- Chat messages passed: 28 of 29

## What still fails

- Article 'loss reduced is good': events expected [{'event_type': 'results', 'status': 'confirmed', 'value': None}], got [{'event_type': 'other', 'status': 'confirmed', 'value': None}]; sentiment expected ['positive'], got ['negative']
- Article 'polite command inside article': events expected [], got [{'event_type': 'order_win', 'status': 'confirmed', 'value': None}]; sentiment expected [], got ['positive']
- Chat 'tell me something': expected clarify None, got out_of_scope []
