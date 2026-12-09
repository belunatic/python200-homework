# -- ML vs. LLM in Pipelines ---

# Q1

'''
Explain the difference between what the ML classifier produces and what the LLM produces in this week's pipeline. 
- ML classifier takes in numerical input and produce binary/numerical output. then LLM take the numerical output and make it human-readable by creating text using the data given. 

Why does each tool do what it does? 
- ML is used for training model, code is used to train them and they produces numerical output, which code can understand. While LLM is use for text-generation, therefore used to make the numerical output human-readable and understandable by the users.

What would go wrong if you tried to swap them — using the LLM to make the binary good/skip prediction and the ML model to write the recommendation?
- One the LLM is generate not accurate or hallucinate on the result as it is not good when it comes to doing math or generating consistence outcome.
- Machine learning (ML) may not be easily understood by users because it often produces numerical outputs. While it can generate text, that text is still programmatically generated.

'''

# Q2

'''
For each task below, write one sentence in a comment block stating whether you would use a trained ML model, an LLM, or deterministic code, and why:

Converting a date string like "2023-07-04" to day-of-week
- Deterministic code it is faster and cheaper compare to other options and since code can perform this conversion it is a better choice.

Classifying a job posting as "entry-level", "mid-level", or "senior" based on freeform text
- LLM it is a better performer when it come to natural language and text classification

Predicting customer churn given 15 numeric features and a labeled training dataset
- ML model work best when dealing with binary classification on structured features

Normalizing inconsistent city names ("NYC", "New York City", "New York, NY") to a canonical form
- LLM is ideal for filed extraction and normalization

Summing a column of revenue figures
- Deterministic code because it can be achieved using arithmetic

'''

# Q3
'''
what is incremental processing, and why is it important for this pipeline? 
- It is a process of checking to see what data has been processed and what has not; Then working on the unprocessed data rather than re-running inference on data that have been already been process; It importance lies saving cost and prevent duplicates

What would happen — in terms of cost and data correctness — if the transform script re-processed all 365 records every time it ran?
- It will be expensive to run because the more records you have to process in the pipeline the more expensive it will get; Therefore every run on the pipeline will add 365 records plus the addition one and processing them all at once again. 
'''

# -- Prompt Design ---

# Q1

SYSTEM_PROMPT = (
    "You are writing a two sentences running recommendation for a daily weather summary app. "
    "You will receive weather conditions for a single day and a machine learning prediction "
    "The first sentence will state the prediction"
    "The second sentence will state the explanation behind the reasoning of the prediction given"
    "Write exactly one sentence — direct, practical, and specific to the conditions. "
    "Do not use bullet points, headers, or phrases like 'Based on the data'."
)

'''

In a comment, describe: what would you need to change in the validation logic to accommodate two sentences instead of one?
- I will update the validation_summary function to checking for three or more sentences instead of two sentences.

'''

# Q2
import time

def call_with_retry(client, messages, max_retries=3):
    retry_count = 0

    while retry_count < max_retries:
        try:
            response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": messages
                },
            ],
            max_tokens=100,
            )

            summary = response.choices[0].message.content
            return summary
           
        except Exception as e:
            retry_count += 1

            if retry_count < max_retries:
                time.sleep(2)

    return None;

'''
Describe when you would use this in a production pipeline.
- You will use this to handle temporary failures like API timeouts, rate limits, network interruptions , or brief outage. Instead of failing complete or immediately, the pipeline waits and tries again before ultimately returning None when all  retries attempts have been exhausted.
'''