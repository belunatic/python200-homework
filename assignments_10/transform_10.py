'''
Video Link: https://youtu.be/jJRHziehyQQ
'''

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

# ML model
classifier = WeatherClassifier("models/weather_classifier.pkl")

# system prompt
SYSTEM_PROMPT = (
    "You are writing a one-sentence running recommendation for a daily weather summary app. "
    "You will receive weather conditions for a single day and a machine learning prediction "
    "about whether the day is good for running. "
    "Write exactly one sentence — direct, practical, and specific to the conditions. "
    "Do not use bullet points, headers, or phrases like 'Based on the data'."
)

# --- Incremental Read ---
@task
def read_new_records():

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

    return to_classify

# --- ML Transform ---

@task
def classify(records):
    predictions = classifier.predict(records)

    enrichment_records = []
    for row, prediction in zip(records, predictions):
        enrichment_records.append({
            "date":             row["date"],
            "good_for_running": prediction.label == "good", #prediction.label == "good" produces a Python bool for the boolean column
            "confidence":       round(prediction.probability, 4), #and round(prediction.probability, 4) produces a plain Python float
            "llm_summary":      None,
        })

    good = sum(1 for p in predictions if p.label == "good")
    confidences = [p.probability for p in predictions]
    print(f"Good days predicted: {good} / {len(predictions)}")
    print(f"Confidence range: {min(confidences):.2f} – {max(confidences):.2f}")

    return enrichment_records

# -- LLM Transform ---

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

@task
def enrich(enrichment_records, raw_records):
    for i, record in enumerate(enrichment_records):
        raw_row = next(r for r in raw_records if r["date"] == record["date"])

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
    return enrichment_records

# --- Load ---
@task
def load(enrichment_records):
    response = (
    supabase.table("weather_enriched")
    .upsert(enrichment_records, on_conflict="date")
    .execute()
    )
    print(f"Upserted {len(response.data)} rows into weather_enriched")
    return len(response.data)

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

# Reflect
'''
 Your ML classifier was trained on one particular city's data (whichever city you chose in Week 3). If you loaded weather for a different city in Week 9 than the one your model was trained on, do you expect the classifier's predictions to be accurate? Why or why not?
 - I expect the classifier prediction to still stand and provide accurate predictions. Because where the data is retrieve is not going to make a different it the features that are to determined the outcome of a good day to run to be as they are. The feature are straight forward, if enough of this is happening then it is not good day to run. But if we start adding feature like humidity, elevation or terrain, then we might need to reconsider the data and model predictions.
'''

'''
The LLM recommendations are generated from the model's prediction and the weather features. Does the LLM have any ability to "override" the classifier, or is it purely additive? What are the implications of that?
- The way the system prompt is set up the LLM does not have the capability to override the classifier, the instruction clearly state to use the information given to it, it is purely additive. The implication of this is that the LLM depend on the result from the classifier, even if the classifier is off or wrong it has to work with that data. This also limits the LLM to gather information from its own training dataset to suggest or make further recommendations. The setup depends on classifier to make LLM summaries.
'''

'''
If you ran this pipeline on 50,000 records instead of 365, what would be your main concern: cost, latency, or something else? How would you address it?
- The main concern will be the latency; Just with 365 I can feel how long it takes to get the results and with 50,000 records, i am sure it will take forever. The way to combat it will be to send the records in batches and not all at once. This way the response will be faster.
- Also cost does not fall far behind, our pipeline uses LLM, so with such records that mean the number of token created is massive, with every record adding cost.
'''