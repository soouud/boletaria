"""GBIF / iNaturalist occurrence fetcher for Boletus model calibration in Madrid."""

from typing import Any, Dict, List
import requests


GBIF_SEARCH_URL = "https://api.gbif.org/v1/occurrence/search"
INAT_DATASET_KEY = "50c9509d-22c7-4a22-a47d-8c48425ef4a7"


def fetch_madrid_boletus_occurrences(
    scientific_name: str = "Boletus edulis",
    min_lat: float = 40.0,
    max_lat: float = 41.15,
    min_lon: float = -4.55,
    max_lon: float = -3.10,
    max_uncertainty_m: float = 250.0,
    limit: int = 300,
    timeout: float = 15.0,
) -> List[Dict[str, Any]]:
    """Query GBIF for research-grade iNaturalist Boletus occurrences in Comunidad de Madrid."""
    params = {
        "scientificName": scientific_name,
        "datasetKey": INAT_DATASET_KEY,
        "country": "ES",
        "decimalLatitude": f"{min_lat},{max_lat}",
        "decimalLongitude": f"{min_lon},{max_lon}",
        "hasCoordinate": "true",
        "limit": limit,
    }
    resp = requests.get(GBIF_SEARCH_URL, params=params, timeout=timeout)
    resp.raise_for_status()
    results = resp.json().get("results", [])

    filtered = []
    for rec in results:
        unc = rec.get("coordinateUncertaintyInMeters")
        if unc is not None and unc > max_uncertainty_m:
            continue
        filtered.append({
            "gbifID": rec.get("gbifID"),
            "species": rec.get("species", scientific_name),
            "lat": rec.get("decimalLatitude"),
            "lon": rec.get("decimalLongitude"),
            "eventDate": rec.get("eventDate"),
            "uncertainty_m": unc,
        })
    return filtered
