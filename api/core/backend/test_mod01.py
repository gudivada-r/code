import os
import requests
url = 'https://rfkoylpcuptzkakmqotq.supabase.co/rest/v1/?apikey=' + os.environ['SUPABASE_KEY']
res = requests.get(url)
paths = res.json().get('definitions', {}).get('mod01_student_profiles', {}).get('properties', {})
print(list(paths.keys()))
