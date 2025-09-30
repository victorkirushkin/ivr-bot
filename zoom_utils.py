import os
import requests
from requests.auth import HTTPBasicAuth
from datetime import datetime, timedelta, timezone

def _get_zoom_creds():
    # читаем креды при каждом вызове — порядок импортов больше не важен
    cid = os.getenv("ZOOM_CLIENT_ID")
    csec = os.getenv("ZOOM_CLIENT_SECRET")
    acc = os.getenv("ZOOM_ACCOUNT_ID")
    if not cid or not csec or not acc:
        print(
            "❌ ZOOM creds missing:",
            f"ZOOM_CLIENT_ID={'ok' if cid else 'MISSING'},",
            f"ZOOM_CLIENT_SECRET={'ok' if csec else 'MISSING'},",
            f"ZOOM_ACCOUNT_ID={'ok' if acc else 'MISSING'}"
        )
        return None, None, None
    return cid, csec, acc

def get_access_token():
    CLIENT_ID, CLIENT_SECRET, ACCOUNT_ID = _get_zoom_creds()
    if not CLIENT_ID:
        return None

    url = "https://zoom.us/oauth/token"
    params = {"grant_type": "account_credentials", "account_id": ACCOUNT_ID}
    try:
        resp = requests.post(
            url,
            params=params,
            auth=HTTPBasicAuth(CLIENT_ID, CLIENT_SECRET),
            timeout=20
        )
    except requests.RequestException as e:
        print("❌ Network error while getting access token:", e)
        return None

    if resp.status_code != 200:
        try:
            body = resp.json()
        except Exception:
            body = resp.text
        print("❌ Ошибка при получении access token:", resp.status_code, body)
        return None

    return resp.json().get("access_token")

def _create_meeting_request(token: str, data: dict):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    return requests.post(
        "https://api.zoom.us/v2/users/me/meetings",
        headers=headers,
        json=data,
        timeout=30
    )

def create_zoom_meeting():
    token = get_access_token()
    if not token:
        print("❌ Не удалось получить access token")
        return None

    # 1) Пробуем запланированную встречу (type=2) — старт через 5 минут (UTC)
    start_dt = datetime.now(timezone.utc) + timedelta(minutes=5)
    start_iso = start_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    scheduled_data = {
        "topic": "Math Battle Conference",
        "type": 2,                 # Scheduled meeting
        "start_time": start_iso,   # будущее время в UTC
        "timezone": "UTC",
        "settings": {
            "join_before_host": True,
            "waiting_room": False,
            "approval_type": 0,
            "audio": "both",
        },
    }

    try:
        resp = _create_meeting_request(token, scheduled_data)
    except requests.RequestException as e:
        print("❌ Network error while creating meeting:", e)
        return None

    if resp.status_code == 201:
        print("✅ Zoom-встреча создана (scheduled)")
        return resp.json().get("join_url")

    # Если не вышло — выводим причину и пробуем мгновенную (type=1)
    try:
        body = resp.json()
    except Exception:
        body = resp.text
    print("⚠️ Не удалось создать scheduled meeting:", resp.status_code, body)

    instant_data = {
        "topic": "Math Battle Conference",
        "type": 1,  # Instant meeting
        "settings": {
            "join_before_host": True,
            "waiting_room": False,
            "approval_type": 0,
            "audio": "both",
        },
    }
    try:
        resp2 = _create_meeting_request(token, instant_data)
    except requests.RequestException as e:
        print("❌ Network error while creating instant meeting:", e)
        return None

    if resp2.status_code == 201:
        print("✅ Zoom-встреча создана (instant)")
        return resp2.json().get("join_url")

    try:
        body2 = resp2.json()
    except Exception:
        body2 = resp2.text
    print("❌ Ошибка при создании встречи:", resp2.status_code, body2)
    return None