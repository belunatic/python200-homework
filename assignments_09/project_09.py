'''
Video Link : https://youtu.be/h6Cc1QGmbxQ
'''

import os
import requests
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))

LATITUDE  = 33.88
LONGITUDE = -118.30

# --- Extract ---
url = "https://archive-api.open-meteo.com/v1/archive"
params = {
    "latitude":   LATITUDE,
    "longitude":  LONGITUDE,
    "start_date": "2023-01-01",
    "end_date":   "2023-12-31",
    "daily": [
        "temperature_2m_max",
        "temperature_2m_min",
        "precipitation_sum",
        "wind_speed_10m_max",
    ],
    "timezone": "America/New_York",
}

response = requests.get(url, params=params)
response.raise_for_status()
daily = response.json()["daily"]
print(f"Fetched {len(daily['time'])} daily records from Open-Meteo")

# --- Transform ---
records = [
    {
        "date":               daily["time"][i],
        "temperature_2m_max": daily["temperature_2m_max"][i],
        "temperature_2m_min": daily["temperature_2m_min"][i],
        "precipitation_sum":  daily["precipitation_sum"][i],
        "wind_speed_10m_max": daily["wind_speed_10m_max"][i],
    }
    for i in range(len(daily["time"]))
]

print(f"First record: { records[0]}\n")
print(f"Last record: { records[-1]}\n")

'''
I expected to get 365 records and I got 365 records
'''

# --- Load ---
db_response = (
    supabase.table("weather_raw")
    .upsert(records, on_conflict="date")
    .execute()
)
print(f"Upserted {len(db_response.data)} rows into weather_raw")

'''
Idempotency tell me that every time I run my script I will get the same output
'''

# --- Verify ---
response = supabase.table("weather_raw").select("*").execute()
#print number or rows
print(f"There are {len(response.data)} rows in the database \n")

#print earliest and latest
earliest = supabase.table("weather_raw").select("date").order('date', desc=False).limit(1).execute()
print(f"Earliest Date: {earliest.data} \n")
latest = supabase.table("weather_raw").select("date").order('date', desc=True).limit(1).execute()
print(f"Latest Date: {latest.data} \n")

#print 2023-07-04
specific_date = supabase.table("weather_raw").select("*").eq('date', '2023-07-04').execute()
print(f" 2023-07-04 row: {specific_date.data}\n")