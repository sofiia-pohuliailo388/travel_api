import requests

BASE_URL = "https://api.artic.edu/api/v1"
FIELDS = "id,title,artist_display,image_id,place_of_origin,date_display"

TIMEOUT = 10


class ArtInstituteError(Exception):
    pass


def fetch_artwork(external_id: str) -> dict:
    try:
        url = f"{BASE_URL}/artworks/{external_id}"
        resp = requests.get(url, params={"fields": FIELDS}, timeout=TIMEOUT)
    except requests.exceptions.RequestException as exc:
        raise ArtInstituteError(f"Could not reach Art Institute API: {exc}") from exc

    if resp.status_code == 404:
        raise ArtInstituteError(f"Artwork with ID '{external_id}' not found in Art Institute API.")

    if not resp.ok:
        raise ArtInstituteError(
            f"Art Institute API returned {resp.status_code} for ID '{external_id}'."
        )

    data = resp.json().get("data", {})
    if not data:
        raise ArtInstituteError(f"No data returned for artwork ID '{external_id}'.")

    return _normalize(data)


def _normalize(data: dict) -> dict:
    image_url = None
    if data.get("image_id"):
        image_url = (
            f"https://www.artic.edu/iiif/2/{data['image_id']}/full/843,/0/default.jpg"
        )

    return {
        "external_id": str(data["id"]),
        "title": data.get("title") or "Untitled",
        "artist": data.get("artist_display"),
        "image_url": image_url,
        "place_of_origin": data.get("place_of_origin"),
        "date_display": data.get("date_display"),
    }
