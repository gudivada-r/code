import os
from supabase import create_client
url = 'https://rfkoylpcuptzkakmqotq.supabase.co'
key = os.environ["SUPABASE_KEY"]
client=create_client(url, key)
try:
    print(client.table('mod10_migration_predictions').select('*').limit(1).execute())
except Exception as e:
    print(e)
