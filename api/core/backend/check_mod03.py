import os
import json
from supabase import create_client

url = 'https://rfkoylpcuptzkakmqotq.supabase.co'
key = os.environ["SUPABASE_KEY"]
client = create_client(url, key)

try:
    print(client.table('mod03_intervention_flags').select('*').limit(1).execute())
except Exception as e:
    print("Mod 03 Error:", e)
