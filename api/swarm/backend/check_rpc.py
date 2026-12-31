import os
import requests
url = 'https://rfkoylpcuptzkakmqotq.supabase.co/rest/v1/?apikey=' + os.environ['SUPABASE_KEY']
res = requests.get(url)
paths = res.json().get('paths', {})
print([k for k in paths.keys() if '/rpc/' in k])
