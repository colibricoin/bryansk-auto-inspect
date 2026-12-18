#!/usr/bin/env python3
"""Negative API checks only: never creates valid customer records or sends emails."""
import json
from pathlib import Path
import urllib.error
import urllib.request

def main():
    env_path = Path(__file__).resolve().parents[2] / ".env"
    values = dict(line.split("=", 1) for line in env_path.read_text().splitlines()
                  if "=" in line and not line.startswith("#"))
    url = values["VITE_SUPABASE_URL"].strip('"')
    key = values["VITE_SUPABASE_PUBLISHABLE_KEY"].strip('"')
    headers = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
    for table in ("requests", "bookings"):
        for extra in ({"status": "confirmed"}, {"admin_note": "forged-note"}, {"name": " "}):
            payload = {"name": "security-negative-test", "phone": "+79000000000", "vehicle_category": "M1", **extra}
            request = urllib.request.Request(f"{url}/rest/v1/{table}", data=json.dumps(payload).encode(), headers=headers, method="POST")
            try:
                with urllib.request.urlopen(request) as response:
                    response.read()
                raise AssertionError(f"Invalid public write unexpectedly succeeded: {table}")
            except urllib.error.HTTPError as error:
                raw = error.read()
                if "application/json" not in error.headers.get("Content-Type", ""):
                    raise AssertionError(f"Gateway prevented database check (HTTP {error.code}); RLS was not exercised") from None
                result = json.loads(raw)
                assert error.code in (401, 403) and result.get("code") == "42501", (table, error.code, result.get("code"))
        print(f"Проверено: {table} отклоняет поддельный статус, заметку и пустое имя")
    request = urllib.request.Request(f"{url}/functions/v1/admin-seo-locations", data=b'{"action":"delete","id":"10342589-5aff-4261-a48b-24a0081c4a7c"}', headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request) as response:
            response.read()
        raise AssertionError("Unauthenticated SEO action unexpectedly succeeded")
    except urllib.error.HTTPError as error:
        error.read()
        assert error.code == 401, error.code
    print("Проверено: SEO-действия без админского токена запрещены")

if __name__ == "__main__":
    main()