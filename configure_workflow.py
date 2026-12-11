from dotenv import load_dotenv
from databricks.sdk import WorkspaceClient

# Load Databricks authentication credentials
load_dotenv()

# Initialize the Databricks workspace client
client = WorkspaceClient()

# Define our existing workflow ID
JOB_ID = 696271677274532

# Retrieve the existing job configuration
job = client.jobs.get(job_id=JOB_ID)

# Display the workflow name
print(f"Job name: {job.settings.name}")

# Display current timeout settings for each task
for task in job.settings.tasks:
    print(
        f"Task: {task.task_key} | "
        f"Timeout: {task.timeout_seconds} seconds"
    )

# Display the maximum concurrent runs
print(
    f"Maximum concurrent runs: "
    f"{job.settings.max_concurrent_runs}"
)