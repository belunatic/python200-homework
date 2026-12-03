from datetime import date
# --- Supabase Connection --- 

# Q1
''' 
what are the two pieces of information supabase-py needs to connect to your project? Where do you find them in the Supabase dashboard, and why should they never be hardcoded in a Python script?
- You will need the Supabase URL and API KEY. 
- The can be located in the Setting section in Supabase dashboard; The URL can be located in project setting section while the API KEY can be found under Api keys section.
- If you end up sharing your code ot the world, you URL and API Key will be exposed and other users may take advantage and using those key information for malicious activities.
'''

# Q2

def get_client():
    import os
    from dotenv import load_dotenv
    from supabase import create_client

    load_dotenv()

    if not os.getenv("SUPABASE_URL"):
        raise ValueError("SUPABASE_URL is missing or not added")

    if not os.getenv("SUPABASE_KEY"):
        raise ValueError("SUPABASE_KEY is missing or not added")

    supabase = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))

    return supabase

supabase_client = get_client()

# Q3

'''
what is Row Level Security (RLS), and why did you disable it on your tables for this course? In what kind of real-world application would you want to keep it enabled?
- RLS is a security level that restrict and control who can read, write, and update data in a given table using.
- It is disabled so out scripts can read and write freely without configuring access policies.
- An application like IG where the owner of the post has read and write access but the view only have the read access.
'''

# --- supabase-py CRUD ---

# Q1

def insert_test_record(supabase):
    today = date.today()

    record = {
            "date":               today,
            "temperature_2m_max": 23,
            "temperature_2m_min": 13,
            "precipitation_sum":  2.3,
            "wind_speed_10m_max": 13,
        }

    response = supabase.table('weather_raw').insert(record).execute()
    print(response.data)

# insert_test_record(supabase_client)

'''
what would happen if you ran the function twice? How would you change the call to make it safe to run multiple times?
- If you run it twice you will get an error stating "duplicate ket value violates unique constraint", and the record will not be added.
- We can use upsert to bypass the error and make it run smoothly with no error.
'''

# Q3

def get_records_by_date_range(supabase, start, end):
    response = supabase.table('weather_raw').select('*').gte('date', start).lte('date', end).execute()

    return response.data

# get todays date
today = date.today()
print(get_records_by_date_range(supabase_client, '2023-12-13', today))

# Q3

'''
explain the difference between insert and upsert in supabase-py. Give a concrete example of when you would choose each. 
- Insert will automatically append to the database if a duplicate key is given that is only when it will give an error stating the constrains have been breached.
- Upsert will do the same as insert but it will add the data if not in database already and if in the database it will replace the data in place; Such capability allow us to bypass any error and run the insertion multiple time without worrying about duplicates
- Insert can be used on event that are record when happening while upsert for ETL pipeline, where the database is feed the same data over and over again.
'''

def safe_upsert(supabase, records):
    response = ( supabase.table('weather_raw')
                .upsert(records, on_conflict="date")
                .execute())

    return response.data

records = [
    {"date":               "2023-12-15",
    "temperature_2m_max": 28.4,
    "temperature_2m_min": 17.2,
    "precipitation_sum":  0.0,
    "wind_speed_10m_max": 12.1,},
    {"date":               "2023-12-16",
    "temperature_2m_max": 28.4,
    "temperature_2m_min": 17.2,
    "precipitation_sum":  0.0,
    "wind_speed_10m_max": 12.1,},
]

print(f" Row affected {len(safe_upsert(supabase_client, records))}")

# --- Idempotency ---

'''
explain why idempotency matters for a data pipeline. Give one concrete example of what goes wrong in a non-idempotent pipeline when the script crashes halfway through and is restarted.
- Idempotency matter more in data pipeline because you want the same result produces when running multiple time be as running it once, with no xtra side effect after a successful run. 
- A concrete example can be when a database insertion operation is being executed and halfway the network goes down; Restarting the script will end up duplicating the data or run to an error due to constrain setup.
'''