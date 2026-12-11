import os
from getpass import getpass
from dotenv import load_dotenv
from databricks.sdk import WorkspaceClient

# Load existing Databricks credentials
load_dotenv()

# Initialize the Databricks workspace client
workspace = WorkspaceClient(
    host=os.getenv("DATABRICKS_HOST"),
    token=os.getenv("DATABRICKS_TOKEN")
)

# Securely accept the webhook URL without displaying it
webhook_url = getpass("Enter your Slack webhook URL: ").strip()

# Validate the webhook URL format
if not webhook_url.startswith("https://hooks.slack.com/services/"):
    raise ValueError("Invalid Slack webhook URL format.")

# Store the webhook URL inside the existing secret scope
workspace.secrets.put_secret(
    scope="nyc_tlc_secrets",
    key="slack_webhook_url",
    string_value=webhook_url
)

print("Slack webhook secret stored successfully.")