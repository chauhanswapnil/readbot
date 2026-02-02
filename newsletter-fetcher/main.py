import base64
import logging
import sys
from datetime import datetime, timezone
import functions_framework

from google.cloud import firestore
from google.cloud import secretmanager
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

PROJECT_ID = "readbot-486010"
GMAIL_LABEL = "Newsletters"
META_DOC_ID = "checkpoint"
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    stream=sys.stdout,
)

_logger = logging.getLogger(__name__)

db = firestore.Client()
secret_client = secretmanager.SecretManagerServiceClient()


def get_secret(secret_name):
    name = f"projects/{PROJECT_ID}/secrets/{secret_name}/versions/latest"
    response = secret_client.access_secret_version(request={"name": name})
    return response.payload.data.decode("UTF-8")


def get_gmail_service():
    creds = Credentials(
        token=None,
        refresh_token=get_secret("gmail-refresh-token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=get_secret("gmail-client-id"),
        client_secret=get_secret("gmail-client-secret"),
        scopes=SCOPES,
    )
    return build("gmail", "v1", credentials=creds)


def get_last_checkpoint():
    doc = db.collection("meta").document(META_DOC_ID).get()
    if doc.exists:
        return doc.to_dict().get("last_timestamp")
    return None


def update_checkpoint(timestamp):
    db.collection("meta").document(META_DOC_ID).set({"last_timestamp": timestamp})


def extract_body(payload):
    if "parts" in payload:
        for part in payload["parts"]:
            if part["mimeType"] == "text/html":
                data = part["body"].get("data")
                if data:
                    return base64.urlsafe_b64decode(data).decode("utf-8")
    if payload["body"].get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8")
    return ""


def parse_headers(headers):
    result = {}
    for h in headers:
        if h["name"] in ["Subject", "From", "Date"]:
            result[h["name"].lower()] = h["value"]
    return result


def fetch_newsletters(service, last_timestamp):
    query = f"label:{GMAIL_LABEL}"
    if last_timestamp:
        query += f" after:{int(last_timestamp)}"

    results = service.users().messages().list(userId="me", q=query).execute()

    return results.get("messages", [])


def store_message(msg_id, data):
    db.collection("newsletters").document(msg_id).set(data)


def process_message(service, msg_id):
    msg = (
        service.users().messages().get(userId="me", id=msg_id, format="full").execute()
    )

    headers = parse_headers(msg["payload"]["headers"])
    body = extract_body(msg["payload"])

    timestamp = int(msg["internalDate"]) // 1000

    data = {
        "subject": headers.get("subject"),
        "sender": headers.get("from"),
        "date": headers.get("date"),
        "snippet": msg.get("snippet"),
        "content": body,
        "timestamp": timestamp,
        "created_at": datetime.now(timezone.utc),
    }

    store_message(msg_id, data)
    return timestamp


@functions_framework.http
def newsletter_fetcher(request):
    _logger.info("Newsletter fetcher triggered.")
    try:
        service = get_gmail_service()
        last_timestamp = get_last_checkpoint()

        messages = fetch_newsletters(service, last_timestamp)
        _logger.info("Fetched %d messages.", len(messages))

        newest_timestamp = last_timestamp or 0

        for msg in messages:
            ts = process_message(service, msg["id"])
            newest_timestamp = max(newest_timestamp, ts)

        if newest_timestamp:
            update_checkpoint(newest_timestamp)
    except Exception as e:
        _logger.error(f"Unknown Error Occured: {str(e)}")
        return (f"Error: {str(e)}", 200)

    return ("OK", 200)
