import os
from dotenv import load_dotenv
from supabase import create_client
from openai import OpenAI
from prefect import task, flow

from weather_model import WeatherClassifier

load_dotenv()
supabase = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))
openai_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
classifier = WeatherClassifier("models/weather_classifier.pkl")

SYSTEM_PROMPT = (
    "You are writing a one-sentence running recommendation for a daily weather summary app. "
    "You will receive weather conditions for a single day and a machine learning prediction "
    "about whether the day is good for running. "
    "Write exactly one sentence — direct, practical, and specific to the conditions. "
    "Do not use bullet points, headers, or phrases like 'Based on the data'."
)

#The read task fetches the new records, applying the incremental check from the ML lesson:

@task
def read_new_records():
    raw_rows = supabase.table("weather_raw").select("*").execute().data
    already_done = {r["date"] for r in supabase.table("weather_enriched").select("date").execute().data}
    return [r for r in raw_rows if r["date"] not in already_done]

# The classify task runs the WeatherClassifier component and builds the enrichment records:
@task
def classify(records):
    predictions = classifier.predict(records)
    return [
        {
            "date":             row["date"],
            "good_for_running": pred.label == "good",
            "confidence":       round(pred.probability, 4),
            "llm_summary":      None,
        }
        for row, pred in zip(records, predictions)
    ]

# The enrich task adds the LLM recommendation to each record. This is the loop from the enrichment lesson:

@task
def enrich(enrichment_records, raw_records):
    by_date = {r["date"]: r for r in raw_records}
    for record in enrichment_records:
        raw = by_date[record["date"]]
        prediction_text = "good for running" if record["good_for_running"] else "not ideal for running"
        user_message = (
            f"Date: {raw['date']}\n"
            f"High: {raw['temperature_2m_max']}°C, Low: {raw['temperature_2m_min']}°C\n"
            f"Precipitation: {raw['precipitation_sum']} mm\n"
            f"Max wind speed: {raw['wind_speed_10m_max']} km/h\n"
            f"Model prediction: {prediction_text} (confidence: {record['confidence']:.0%})"
        )
        try:
            response = openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                max_tokens=100,
            )
            record["llm_summary"] = response.choices[0].message.content.strip() or "Recommendation unavailable."
        except Exception as e:
            print(f"API error on {record['date']}: {e}")
            record["llm_summary"] = "Recommendation unavailable."
    return enrichment_records

# The load task upserts the finished records:
@task
def load(enrichment_records):
    result = supabase.table("weather_enriched").upsert(enrichment_records, on_conflict="date").execute()
    return len(result.data)

# The flow calls the tasks in order and passes the output of one to the next.

@flow(log_prints=True) #@flow(log_prints=True) tells Prefect to capture every print() in the flow and its tasks as part of the run's log. 
def double_transform_flow():
    records = read_new_records()
    if not records:
        print("Nothing to do — all records already enriched.")
        return

    print(f"Processing {len(records)} new records")
    enrichment_records = classify(records)
    enrichment_records = enrich(enrichment_records, records)
    count = load(enrichment_records)
    print(f"Loaded {count} enriched records")


if __name__ == "__main__":
    double_transform_flow()