import os
from dotenv import load_dotenv
from supabase import create_client
from openai import OpenAI
from prefect import task, flow

from weather_model import WeatherClassifier

load_dotenv()
# supabase client
supabase = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))

# openAI client
client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
# --- Incremental Read ---

#fetch all rows from weather_raw
raw_response = supabase.table("weather_raw").select("*").execute()
raw_rows = raw_response.data

#fetch all rows from weather_enriched
enriched_response = supabase.table("weather_enriched").select("*").execute()
enriched_rows = enriched_response.data

#date already enriched
already_done = {row["date"] for row in enriched_response.data}

#date that need to be processed
to_classify = [row for row in raw_rows if row["date"] not in already_done]

# result print
print(f"There are {len(raw_rows)} records in the weather_raw table")
print(f"There are {len(already_done)} records that have been enriched already")
print(f"There will be {len(to_classify)} records that will be processed")

# --- ML Transform ---

from weather_model import WeatherClassifier

classifier = WeatherClassifier("models/weather_classifier.pkl")
predictions = classifier.predict(to_classify)

enrichment_records = []
for row, prediction in zip(to_classify, predictions):
    enrichment_records.append({
        "date":             row["date"],
        "good_for_running": prediction.label == "good", #prediction.label == "good" produces a Python bool for the boolean column
        "confidence":       round(prediction.probability, 4), #and round(prediction.probability, 4) produces a plain Python float
        # llm_summary will be added in the next lesson
    })

good = sum(1 for p in predictions if p.label == "good")
confidences = [p.probability for p in predictions]
print(f"Good days predicted: {good} / {len(predictions)}")
print(f"Confidence range: {min(confidences):.2f} – {max(confidences):.2f}")

# -- LLM Transform ---

SYSTEM_PROMPT = (
    "You are writing a one-sentence running recommendation for a daily weather summary app. "
    "You will receive weather conditions for a single day and a machine learning prediction "
    "about whether the day is good for running. "
    "Write exactly one sentence — direct, practical, and specific to the conditions. "
    "Do not use bullet points, headers, or phrases like 'Based on the data'."
)

def make_user_message(row, good_for_running, confidence):
    prediction_text = "good for running" if good_for_running else "not ideal for running"
    return (
        f"Date: {row['date']}\n"
        f"High: {row['temperature_2m_max']}°C, Low: {row['temperature_2m_min']}°C\n"
        f"Precipitation: {row['precipitation_sum']} mm\n"
        f"Max wind speed: {row['wind_speed_10m_max']} km/h\n"
        f"Model prediction: {prediction_text} (confidence: {confidence:.0%})"
    )

# validate the output text making sure it only return one sentence
def validate_summary(text):
    text = text.strip()
    if not text:
        return None
    # Reject if more than two sentences (simple heuristic)
    sentences = [s for s in text.split(".") if s.strip()]
    if len(sentences) > 2:
        return None
    return text

for i, record in enumerate(enrichment_records):
    raw_row = next(r for r in to_classify if r["date"] == record["date"])

    try:    # The try/except catches network errors and API failures
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": make_user_message(
                    raw_row, record["good_for_running"], record["confidence"]
                )},
            ],
            max_tokens=100,
        )
        raw_summary = response.choices[0].message.content
        summary = validate_summary(raw_summary) or "Recommendation unavailable." 

    except Exception as e: ##  Recording "Recommendation unavailable." rather than crashing means the pipeline can finish and you can investigate failed records afterward
        print(f"  API error on {record['date']}: {e}")
        summary = "Recommendation unavailable."

    record["llm_summary"] = summary
    #keep tab on where we at on LLM summary
    if (i + 1) % 50 == 0:
            print(f"  Enriched {i + 1} / {len(enrichment_records)} records...")

# --- Load ---
response = (
supabase.table("weather_enriched")
.upsert(enrichment_records, on_conflict="date")
.execute()
)
print(f"Upserted {len(response.data)} rows into weather_enriched")

# --- Step 5: Verify ---

check = supabase.table("weather_enriched").select("*").execute()

print(f"\nThere are {len(check.data)} rows\n")

for row in check.data[:5]:
    print(f"{row['date']} | good={row['good_for_running']} | conf={row['confidence']:.2f}")
    print(f"  {row['llm_summary']}")
    print()

# Count how many were classified as good (optional)
good_count = (
    supabase.table("weather_enriched")
    .select("date", count="exact")
    .eq("good_for_running", True)
    .execute()
)
print(f"Good-for-running days in weather_enriched: {good_count.count}")

'''
The LLM summaries reflect the weather accurately.

A good is:

2023-04-09 | good=True | conf=0.92
  Today is ideal for running with pleasant temperatures, no rain, and manageable wind conditions.

One that seems off is:

2023-04-10 | good=True | conf=0.86
  Recommendation unavailable.

The weaker one seem to have run into the default check where it produced two sentences and branded a 'Recommendation unavailable'. 
'''