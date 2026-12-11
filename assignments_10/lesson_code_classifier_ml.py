'''
CODE SUMMARY:

- READING ROWS from weather_raw, then passing them to the WeatherClassifier component and reading back a label and confidence for each — that is the ML inference step.
- The INCREMENTAL PROCESSING check ensures the pipeline only does new work on each run. The result is a list of enrichment records with date, good_for_running, and confidence, ready for the LLM step.
'''

import os
import pandas as pd
from dotenv import load_dotenv
from supabase import create_client

'''
ML Inference
'''

'''
Step 1 (Extract)
- Load the env variable
- COnnect to Supabase
'''
load_dotenv()
supabase = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))

response = supabase.table("weather_raw").select("*").execute()
raw_rows = response.data
print(f"Fetched {len(raw_rows)} rows from weather_raw")

'''
Step 1.1 (Incremental Processing)
- A way to save money and only process the NEW DATA CHEAPLY (This is the difference between a one-time backfill and a repeated incremental run. It's why, in the cloud, a scheduled job can process only new data cheaply. )
- - Before classifying all 365 records, check which dates are already in weather_enriched
- - There is no reason to re-run inference on records you have already processed — and if something went wrong with the LLM step last time, you want to be able to re-run only the enrichment without re-running the classifier.
'''

enriched_response = supabase.table("weather_enriched").select("date").execute()
already_done = {row["date"] for row in enriched_response.data}

to_classify = [row for row in raw_rows if row["date"] not in already_done]
print(f"Records to classify: {len(to_classify)} (skipping {len(already_done)} already enriched)")
print(f"\n{to_classify[0]}")

'''
STEP 2 (Transform - Running the Classifier - ML model)
- Import the WeatherClassifier component and predict on the records. 
- Its predict() method takes a list of dictionaries — exactly the shape to_classify already has 
— and returns one Prediction per record, in the same order.
'''

from weather_model import WeatherClassifier

classifier = WeatherClassifier("models/weather_classifier.pkl")
predictions = classifier.predict(to_classify)

good = sum(1 for p in predictions if p.label == "good")
confidences = [p.probability for p in predictions]
print(f"Good days predicted: {good} / {len(predictions)}")
print(f"Confidence range: {min(confidences):.2f} – {max(confidences):.2f}")

'''
Step 2.1 ( Building Enrichment Records)
'''

enrichment_records = []
for row, prediction in zip(to_classify, predictions):
    enrichment_records.append({
        "date":             row["date"],
        "good_for_running": prediction.label == "good", #prediction.label == "good" produces a Python bool for the boolean column
        "confidence":       round(prediction.probability, 4), #and round(prediction.probability, 4) produces a plain Python float
        # llm_summary will be added in the next lesson
    })

print("Sample enrichment records:")
for r in enrichment_records[:3]:
    print(r)

'''
Step 2.1.1 ( Sanity- Checking the output) (Optional, but recommended)
- Before wiring in the LLM, take a quick look at the predictions:
'''

good_days = [r for r in enrichment_records if r["good_for_running"]]
skip_days = [r for r in enrichment_records if not r["good_for_running"]]

print(f"Good days: {len(good_days)} ({len(good_days)/len(enrichment_records):.0%})")
print(f"Skip days: {len(skip_days)}")

# Show a few high-confidence and borderline predictions
enrichment_records.sort(key=lambda r: r["confidence"], reverse=True)
print("\nHighest confidence (good for running):")
for r in enrichment_records[:3]:
    print(f"  {r['date']}: {r['confidence']:.3f}")

enrichment_records.sort(key=lambda r: abs(r["confidence"] - 0.5))
print("\nMost borderline (closest to 0.5 confidence):")
for r in enrichment_records[:3]:
    print(f"  {r['date']}: {r['confidence']:.3f}")

'''
LLM Enrichment and Writing to weather_enriched
'''

'''
STEP 3 (Designing the Prompt)
- The LLM receives two kinds of information: 
    - the raw weather features for the day, 
    - and the ML model's prediction. 
- The goal is a single sentence that a runner could act on — direct, practical, no padding.
'''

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

'''
STEP 4a (Calling the OpenAI API)
- With enrichment records from the ML step in hand, iterate over them and call the API:
'''

import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

# raw_rows is the original list of dicts from weather_raw
# enrichment_records is the list from the ML step, indexed in the same order

'''for i, record in enumerate(enrichment_records): #enrichment_records variable is on line 64
    raw_row = next(r for r in to_classify if r["date"] == record["date"])

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": make_user_message(
                    raw_row,
                    record["good_for_running"],
                    record["confidence"],
                ),
            },
        ],
        max_tokens=100, # max_tokens=100 caps the response length. One sentence should never need more than 50 tokens, but a generous cap prevents runaway completions without cutting off legitimate output.
    )

    summary = response.choices[0].message.content.strip()
    record["llm_summary"] = summary

    if (i + 1) % 50 == 0:
        print(f"  Enriched {i + 1} / {len(enrichment_records)} records...")
'''

'''
--------------------------------
STEP 4b ( Calling the OpenAI API and Handling Unexpected Responses)
- Robustness matters more than perfection in automated pipelines.
--------------------------------
'''

def validate_summary(text):
    text = text.strip()
    if not text:
        return None
    # Reject if more than two sentences (simple heuristic)
    sentences = [s for s in text.split(".") if s.strip()]
    if len(sentences) > 2:
        return None
    return text

# --- LLM Transform ---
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

'''
STEP 5 ( Writing to weather_enriched - Writing to Supabase)
- Once all records have an llm_summary, upsert them into weather_enriched
'''

# --- Load ---
response = (
supabase.table("weather_enriched")
.upsert(enrichment_records, on_conflict="date")
.execute()
)
print(f"Upserted {len(response.data)} rows into weather_enriched")

'''
STEP 6 ( Spot-Checking the Output)
- Query weather_enriched to confirm the results look right
'''

check = supabase.table("weather_enriched").select("*").limit(5).execute()
for row in check.data:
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