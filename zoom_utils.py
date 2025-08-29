import requests
from requests.auth import HTTPBasicAuth
import os


CLIENT_ID = os.getenv("ZOOM_CLIENT_ID")
CLIENT_SECRET = os.getenv("ZOOM_CLIENT_SECRET")
ACCOUNT_ID = os.getenv("ZOOM_ACCOUNT_ID")

def get_access_token():
    url = "https://zoom.us/oauth/token"
    params = {
        "grant_type": "account_credentials",
        "account_id": ACCOUNT_ID
    }
    response = requests.post(url, params=params, auth=HTTPBasicAuth(CLIENT_ID, CLIENT_SECRET))
    if response.status_code != 200:
        print("❌ Ошибка при получении access token:", response.status_code, response.text)
        return None
    return response.json().get("access_token")

def create_zoom_meeting():
    token = get_access_token()
    if not token:
        print("❌ Не удалось получить access token")
        return None

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    data = {
        "topic": "Math Battle Conference",
        "type": 2,  # Scheduled meeting
        "start_time": "2025-01-01T00:00:00Z",  # Можно задать любое ближайшее время
        "timezone": "UTC",
        "settings": {
            "join_before_host": True,
            "waiting_room": False,
            "approval_type": 0,
            "audio": "both"
        }
    }

    response = requests.post("https://api.zoom.us/v2/users/me/meetings", headers=headers, json=data)
    if response.status_code == 201:
        print("✅ Zoom-встреча создана успешно")
        return response.json().get("join_url")
    else:
        print("❌ Ошибка при создании встречи:", response.status_code, response.text)
        return None