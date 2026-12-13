'''
Video Link: https://youtu.be/bxGSSWaSayk
'''

import os
import json
from dotenv import load_dotenv
from supabase import create_client
from openai import OpenAI

import requests
from prefect import task

from weather_model import WeatherClassifier

load_dotenv()

# LOAD THE CONSTANTS

supabase = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))
openai_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

with open("models/weather_classifier_metadata.json") as f:
    metadata = json.load(f)
FEATURES = metadata["features"]

SYSTEM_PROMPT = (
    "You are to write a one-sentence running recommendation for a daily weather summary app. "
    "You will receive weather conditions for a single day and a machine learning prediction "
    "about whether the day is good for running. "
    "Write exactly one sentence — direct, practical, specific to the conditions, and less than 15 words. "
    "Do not use bullet points, headers, or phrases like 'Based on the data', keep it short and clear."
)

# Location: Gardena, CA, 90247
LATITUDE  = 33.88
LONGITUDE = -118.30

@task(retries=2, retry_delay_seconds=10)
def extract() -> list:
    '''
    Extract the weather data from Open_Meteo API

    Return:
        Weather records for a given period.
    '''
    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude":   LATITUDE,
        "longitude":  LONGITUDE,
        "start_date": "2023-01-01",
        "end_date":   "2023-12-31",
        "daily": FEATURES,
        "timezone": "America/New_York",
    }
    response = requests.get(url, params=params)
    #check for request failures
    response.raise_for_status()

    daily = response.json()["daily"]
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

    print(f"Extracted {len(records)} daily records from Open-Meteo API")
    return records

# LOAD

@task(retries=2, retry_delay_seconds=5)
def load_raw(records: list) -> None:
    '''
    Load the extracted / raw data to the Supabase Database

    Args:
        Records from the Open-Meteo
    '''
    response = (
        supabase.table("weather_raw")
        .upsert(records, on_conflict="date")
        .execute()
    )
    print(f"Upserted {len(response.data)} rows into weather_raw") 

@task
def transform(raw_records: list) -> list:

    '''
        Double-transforming, using ML model for classifying the records and LLM to produce a human-readable summary

        Args:
            Records to be transformed
        
        Return:
            A list of records that contains the prediction, probability, and llm summary of each record 
    '''
    # --- Incremental check ---
    already_done = {
        r["date"]
        for r in supabase.table("weather_enriched").select("date").execute().data
    }
    to_process = [r for r in raw_records if r["date"] not in already_done]
    print(f"Records to transform: {len(to_process)} (skipping {len(already_done)} already enriched)")

    if not to_process:
        print("All records already enriched — nothing to do.")
        return []

    # --- ML classify ---
    # ML model
    classifier = WeatherClassifier("models/weather_classifier.pkl")

    # predict
    predictions = classifier.predict(to_process)

    # print(f"Predictions array after classifier: {predictions}")
    # print(f"Probability array after classifier: {probabilities}")
    # print(f"ML classification complete. Good days: {int(predictions.sum())} / {len(predictions)}")

    enrichment_records = []
    for row, prediction in zip(to_process, predictions):
        enrichment_records.append({
            "date":             row["date"],
            "good_for_running": prediction.label == "good", #prediction.label == "good" produces a Python bool for the boolean column
            "confidence":       round(prediction.probability, 4), #and round(prediction.probability, 4) produces a plain Python float
            "llm_summary":      None,
        })

    # --- LLM enrich ---
    for i, record in enumerate(enrichment_records):
        raw_row = to_process[i]
        prediction_text = "good for running" if record["good_for_running"] else "not ideal for running"
        user_message = (
            f"Date: {raw_row['date']}\n"
            f"High: {raw_row['temperature_2m_max']}°C, Low: {raw_row['temperature_2m_min']}°C\n"
            f"Precipitation: {raw_row['precipitation_sum']} mm\n"
            f"Max wind speed: {raw_row['wind_speed_10m_max']} km/h\n"
            f"Model prediction: {prediction_text} (confidence: {record['confidence']:.0%})"
        )
        try:
            response = openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": user_message},
                ],
                max_tokens=100,
            )
            record["llm_summary"] = response.choices[0].message.content.strip() or "Recommendation unavailable."
        except Exception as e:
            #LLM failures are caught and replaced with a fallback string rather than crashing the task.
            print(f"  LLM error on {record['date']}: {e}")
            record["llm_summary"] = "Recommendation unavailable."

        # Progress logs every 50 records make long-running transforms easy to follow in the Prefect UI.
        if (i + 1) % 50 == 0:
            print(f"  LLM enriched {i + 1} / {len(enrichment_records)} records")

    print(f"Transform complete: {len(enrichment_records)} records enriched")
    return enrichment_records

# LOAD
@task(retries=2, retry_delay_seconds=5)
def load_enriched(enrichment_records: list) -> None:
    '''
    Insert records to the weather_enriched database

    Args:
        Records of enriched records
    '''
    #The guard on not enrichment_records handles the case where the transform task found nothing to process — the task exits cleanly rather than sending an empty upsert to the database.
    if not enrichment_records:
        print("No new enrichment records to load.")
        return

    response = (
        supabase.table("weather_enriched")
        .upsert(enrichment_records, on_conflict="date")
        .execute()
    )
    print(f"Upserted {len(response.data)} rows into weather_enriched")

# FLOW (ORCHESTRATOR)

from prefect import flow

@flow(log_prints=True)
def etl_pipeline():
    raw_records        = extract()
    load_raw(raw_records)
    enrichment_records = transform(raw_records)
    load_enriched(enrichment_records)
    print("Pipeline complete.")

if __name__ == "__main__":
    etl_pipeline()