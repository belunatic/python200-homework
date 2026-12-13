# -- Prefect Orchestration ---

# Q1

'''
what is the difference between a @task and a @flow in Prefect? 
- @task is a single focus unit of work
- @flow is the orchestrator that calls tasks in order and manage the run as a whole 

You have a helper function that converts a temperature from Celsius to Fahrenheit — a pure, in-memory calculation with no I/O. Would you decorate it with @task? Why or why not?
- I would not decorated with @task because it would be an overkill or waste of resource, and the function is simple with no complication at all.
'''

# Q2

'''
Write just the decorator line for a task named call_api that retries up to 3 times with a 30-second delay between attempts.

@task(retries=3, retry_delay_seconds=30)

'''

# Q3

'''
You run your pipeline and the Prefect UI shows: extract is Completed, load_raw is Completed, transform is Failed, load_enriched never ran. In a comment block, describe: where in the UI do you look to understand what went wrong, and what specific information would you expect to find there?

- in the FLOW option click on the run to see all the individual tasks and their states. The Logs tab shows everything Prefect captured during the run, so the run information will be stored in the Logs 
'''

# --- Production Patterns --

# Q1

'''
In a comment block, explain what raise_for_status() does and why it is better than writing if response.status_code != 200: print("error") in a pipeline task. 

- raise_for_status() if there is an error it will raise an error/ exception cause the flow of the pipeline to stop and not continue further.
- It is a better than response.status_code != 200: print("error") because it actually stop the flow, prevent executing the rest of the pipeline with false or corrupted data while the other alternative create a silent fail which will not be detected until too late.

What happens to downstream tasks in each case when the API returns a 500 error?
- raise_for_status() will raise an exception/error and downstream task will not run.
- the alternative will silent fail and downstream task s will continue running
'''

# Q2

'''
Your load_raw task uses upsert with on_conflict="date" instead of insert. The pipeline crashes halfway through the transform step. You fix the bug and re-run from the beginning. In a comment block, explain: 

what does upsert protect you from in this scenario?
- upsert is update and insert mashed together, so if a record exist just update it, and if it does not then insert it. Since we are using "on_conflict=date", if the date does not exist, then add it, and if it does, ignore it. Therefore upsert protect us from duplicating records and re-processing data that is already processed.

What would happen if you had used plain insert instead?
- if we used the insert, we would get a lot of duplicates and every-run will result to reprocessing the already processing and saving the similar data in our database
'''

# Q3

'''
Write a task stub — just the function signature, decorator, and a single log line — that uses get_run_logger() to log an INFO message saying how many enrichment records were upserted. The function should accept enrichment_records (a list) as its argument.

@task
def load_enriched(enrichment_records: list) -> None:
    logger = get_run_logger()
    logger.info(f"Upserting {len(enrichment_records)} enrichment records")

'''

# Q4

'''
explain how the incremental processing check in the transform task contributes to idempotency. 
- Increment processing is checking if a particular record already exist and has been processed before attempting to transforming them. If the pipeline crashes during the LLM enrichment step after processing 200 of 365 records, re-running picks up from record 201 — not from the beginning. The 200 already-written records in weather_enriched are detected and skipped. This matters for LLM calls especially: re-processing records you have already paid for is waste.

If you removed it and the pipeline ran the ML and LLM steps on all 365 records every time, what would be the practical consequences (in terms of cost, time, and data correctness)?

- The practical consequences are that the pipeline will always process all the records, in this case all the 365 records every time.
- It will cost a lot more because every LLM run on each record is going to aggregate and cost more
- The time to transform the data will take longer as the records get more and more and that will definitely slow down the pipeline process.
- Data correctness will wont be affected much but the LLM Summary will definitely become a problem as we will have to re-write all of them or pass them through the LLM
'''