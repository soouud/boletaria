"""Meteorological data ingestion (Open-Meteo, AEMET), persistent local history store, GBIF validation, and microclimate downscaling."""

from .store import WeatherHistoryStore

__all__ = ["WeatherHistoryStore"]
