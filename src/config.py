import os

from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv(
    "API_URL",
    "https://ckan.publishing.service.gov.uk/api/3/action/package_show"
)

DATASET_ID = os.getenv(
    "DATASET_ID",
    "2a67d1ee-8f1b-43a3-8bc6-e8772d162a3c"
)

HTTP_TIMEOUT = int(os.getenv("HTTP_TIMEOUT", "30"))

DOWNLOAD_TIMEOUT = int(os.getenv("DOWNLOAD_TIMEOUT", "60"))

RELEASE_TOLERANCE_SECONDS = int(
    os.getenv("RELEASE_TOLERANCE_SECONDS", "3600")
)

MAX_DATA_AGE_DAYS = int(os.getenv("MAX_DATA_AGE_DAYS", "14"))

def get_db_config():
    return {
        "host": os.environ["POSTGRES_HOST"],
        "port": int(os.environ["POSTGRES_PORT"]),
        "dbname": os.environ["POSTGRES_DB"],
        "user": os.environ["POSTGRES_USER"],
        "password": os.environ["POSTGRES_PASSWORD"]
    }