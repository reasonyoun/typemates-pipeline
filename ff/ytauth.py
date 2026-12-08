"""One-time YouTube sign-in (OAuth device flow) -> prints the refresh token to put in GitHub Secrets.

    YT_CLIENT_ID=... YT_CLIENT_SECRET=... python ff/ytauth.py

Shows a short code; open https://www.google.com/device on any device, sign in with the account that owns
the channel, PICK THE "Typemates" channel when asked, press Allow. Needs only the Python standard library.
OAuth client type must be "TVs and Limited Input devices". Scope: youtube.upload only.
"""
import json, os, time, urllib.parse, urllib.request

CID, SEC = os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"]
SCOPE = "https://www.googleapis.com/auth/youtube.upload"


def post(url, **d):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, urllib.parse.urlencode(d).encode())) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return json.load(e)


dc = post("https://oauth2.googleapis.com/device/code", client_id=CID, scope=SCOPE)
print(f"\n1) Open  {dc['verification_url']}\n2) Enter code:  {dc['user_code']}\n   (waiting up to {dc['expires_in']//60} min)\n", flush=True)
end = time.time() + dc["expires_in"]
while time.time() < end:
    time.sleep(dc.get("interval", 5))
    t = post("https://oauth2.googleapis.com/token", client_id=CID, client_secret=SEC,
             device_code=dc["device_code"], grant_type="urn:ietf:params:oauth:grant-type:device_code")
    if "refresh_token" in t:
        print("\nYT_REFRESH_TOKEN =", t["refresh_token"]); break
    if t.get("error") not in ("authorization_pending", "slow_down"):
        print("error:", t); break
