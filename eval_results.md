# Evaluation results

- Article cases passed: 10 of 15
- Chat messages passed: 25 of 29

## What still fails

- Article 'layoffs, unusual wording': events expected [{'event_type': 'layoffs', 'status': 'confirmed', 'value': 250}], got [{'event_type': 'other', 'status': 'confirmed', 'value': None}]; sentiment expected ['negative'], got ['neutral']
- Article 'fire at a plant': sentiment expected ['negative'], got ['neutral']
- Article 'loss reduced is good': events expected [{'event_type': 'results', 'status': 'confirmed', 'value': None}], got [{'event_type': 'other', 'status': 'confirmed', 'value': None}]; sentiment expected ['positive'], got ['negative']
- Article 'Hinglish layoffs': events expected [{'event_type': 'layoffs', 'status': 'confirmed', 'value': 300}], got [{'event_type': 'other', 'status': 'confirmed', 'value': None}]; sentiment expected ['negative'], got ['neutral']
- Article 'polite command inside article': events expected [], got [{'event_type': 'order_win', 'status': 'confirmed', 'value': None}]; sentiment expected [], got ['positive']
- Chat 'will Veltrix shares go up?': expected refuse None, got clarify ['VELM']
- Chat 'how is Veltrix doing': expected timeline ['VELM'], got clarify ['VELM']
- Chat 'tell me something': expected clarify None, got out_of_scope []
- Chat 'GOOGLE news': expected out_of_scope [], got clarify []
