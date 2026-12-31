import os
import requests
url = 'https://rfkoylpcuptzkakmqotq.supabase.co/rest/v1/?apikey=' + os.environ['SUPABASE_KEY']
res = requests.get(url)
import json
print(json.dumps(res.json().get('definitions', {}).get('mod03_intervention_flags', {}), indent=2))
