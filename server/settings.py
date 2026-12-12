"""Settings, all from the environment (see .env.example)."""
import os

import tiers

NOTES = os.environ.get("HELIOS_NOTES", "/notes")
LEDGER = os.environ.get("HELIOS_LEDGER", "/ledger/helios.db")
PAPERLESS_URL = os.environ.get("PAPERLESS_URL", "http://paperless:8000").rstrip("/")
PAPERLESS_USER = os.environ.get("PAPERLESS_USER", "admin")
PAPERLESS_PASSWORD = os.environ.get("PAPERLESS_PASSWORD", "")
INFLUX_URL = os.environ.get("INFLUX_URL", "http://influxdb:8086").rstrip("/")
INFLUX_TOKEN = os.environ.get("INFLUX_TOKEN", "")

DEFAULT_TIER = tiers.parse(os.environ.get("HELIOS_DEFAULT_TIER") or "local")
MEDIA_TIER = tiers.parse(os.environ.get("HELIOS_MEDIA_TIER") or "open")
EXPENSES_TIER = tiers.parse(os.environ.get("HELIOS_EXPENSES_TIER") or "local")
HEALTH_TIER = tiers.parse(os.environ.get("HELIOS_HEALTH_TIER") or "local")
FOLDER_TIERS = tiers.folder_rules(os.environ.get("HELIOS_FOLDER_TIERS", ""))
