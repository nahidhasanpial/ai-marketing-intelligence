import requests

ACCESS_TOKEN = "EAAUiYZCZBAdAwBQ16jniudTzls9ZAESwWoBprHHqEIDXzKvreV1NU6ORHV8ZB8yEZAqtDIdsOXBXegQwQve9zxUATtQukR8ONMzx8QeNLV9o8ISeMNrUMj1ujLDR8qapHYYgzNVl97FT114d2ILi9MjZBNgoWZBDuupEDyu8UqlGHmhZAPeJd6oJjw2VNjZCumfRfRoBE92Q11iXyiE1k8tEPIZB39Yji70bP9"

url = "https://graph.facebook.com/v23.0/ads_archive"

params = {
    "search_terms": "nike",
    "ad_reached_countries": "['BD']",
    "ad_active_status": "ALL",
    "fields": "page_name,ad_creative_body,ad_snapshot_url",
    "limit": 10,
    "access_token": ACCESS_TOKEN
}

response = requests.get(url, params=params)
data = response.json()

print("FULL RESPONSE:")
print(data)

print("\nFetched Ads:\n")

for ad in data.get("data", []):
    print("Page:", ad.get("page_name"))
    print("Ad Text:", ad.get("ad_creative_body"))
    print("Ad Link:", ad.get("ad_snapshot_url"))
    print("---------------")
