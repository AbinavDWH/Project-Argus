import urllib.request
import json
import time
import sys
from pymongo import MongoClient

# Configure MongoDB connection
MONGO_URI = 'mongodb://root:rootpassword@localhost:27017/pulse_datalake?authSource=admin'
INGESTION_URL_GITHUB = 'http://localhost:3001/webhooks/github'
INGESTION_URL_JIRA = 'http://localhost:3001/webhooks/jira'

def send_post(url, headers, data):
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode('utf-8'),
        headers={**headers, 'Content-Type': 'application/json'}
    )
    try:
        with urllib.request.urlopen(req) as response:
            return response.status, json.loads(response.read().decode('utf-8'))
    except Exception as e:
        print(f"❌ Failed to send request to {url}: {e}")
        return None, None

def main():
    print("🚀 Starting smoke test for Project Argus Telemetry Pipeline...")
    
    # Connect to MongoDB
    try:
        client = MongoClient(MONGO_URI)
        db = client.get_default_database(default='pulse_datalake')
        raw_events_col = db['raw_events']
        metrics_col = db['metrics']
        print("✅ Connected to MongoDB successfully.")
    except Exception as e:
        print(f"❌ Could not connect to MongoDB: {e}")
        sys.exit(1)

    # 1. Clear previous test collections to make verification unambiguous (optional, but clean)
    # We will search specifically for our test user to avoid deleting other data
    test_user_git = 'test-github-user-123'
    test_user_jira = 'test-jira-user-456'
    
    # Delete previous test entries
    raw_events_col.delete_many({"payload.sender.login": test_user_git})
    raw_events_col.delete_many({"payload.user.displayName": test_user_jira})
    metrics_col.delete_many({"source": "github", "event_type": "pull_request"})
    metrics_col.delete_many({"source": "jira", "event_type": "jira:issue_updated"})
    
    print("🧹 Cleaned old test documents.")

    # 2. Trigger GitHub Webhook
    github_payload = {
        "sender": {
            "login": test_user_git
        },
        "repository": {
            "full_name": "test-owner/test-repo"
        },
        "head_commit": {
            "author": {
                "email": "test-github-user-123@example.com"
            }
        }
    }
    print(f"📤 Posting GitHub webhook event to {INGESTION_URL_GITHUB}...")
    status, res = send_post(
        INGESTION_URL_GITHUB, 
        {"x-github-event": "pull_request"}, 
        github_payload
    )
    if status == 202:
        print(f"✅ GitHub webhook accepted: {res}")
    else:
        print(f"❌ GitHub webhook failed with status {status}")
        sys.exit(1)

    # 3. Trigger Jira Webhook
    jira_payload = {
        "webhookEvent": "jira:issue_updated",
        "user": {
            "displayName": test_user_jira,
            "emailAddress": "test-jira-user-456@example.com"
        },
        "issue": {
            "key": "TEST-789",
            "fields": {
                "status": {
                    "name": "Done"
                },
                "customfield_10016": 8
            }
        }
    }
    print(f"📤 Posting Jira webhook event to {INGESTION_URL_JIRA}...")
    status, res = send_post(
        INGESTION_URL_JIRA,
        {},
        jira_payload
    )
    if status == 202:
        print(f"✅ Jira webhook accepted: {res}")
    else:
        print(f"❌ Jira webhook failed with status {status}")
        sys.exit(1)

    # 4. Wait for processing
    wait_time = 4
    print(f"⏳ Waiting {wait_time} seconds for RabbitMQ and Analytics Engine to process...")
    time.sleep(wait_time)

    # 5. Verify Database State
    print("\n🔍 Verifying database collections...")
    
    # Check raw_events
    git_raw = raw_events_col.find_one({"payload.sender.login": test_user_git})
    jira_raw = raw_events_col.find_one({"payload.user.displayName": test_user_jira})
    
    if git_raw:
        print(f"✅ Found raw GitHub event in raw_events. ID: {git_raw['_id']}")
    else:
        print("❌ Missing raw GitHub event in raw_events!")
        
    if jira_raw:
        print(f"✅ Found raw Jira event in raw_events. ID: {jira_raw['_id']}")
    else:
        print("❌ Missing raw Jira event in raw_events!")

    # Check metrics
    git_metric = metrics_col.find_one({"source": "github", "event_type": "pull_request"})
    jira_metric = metrics_col.find_one({"source": "jira", "event_type": "jira:issue_updated"})

    if git_metric:
        print(f"✅ Found calculated GitHub metrics: {git_metric}")
    else:
        print("❌ Missing GitHub metrics in metrics collection!")

    if jira_metric:
        print(f"✅ Found calculated Jira metrics: {jira_metric}")
    else:
        print("❌ Missing Jira metrics in metrics collection!")

    if git_raw and jira_raw and git_metric and jira_metric:
        print("\n🎉 SMOKE TEST COMPLETED SUCCESSFULLY! Telemetry pipeline is fully operational end-to-end.")
        sys.exit(0)
    else:
        print("\n❌ SMOKE TEST FAILED! Some pipeline components are not producing the expected database documents.")
        sys.exit(1)

if __name__ == '__main__':
    main()
