"""Health: one set of numbers per day, in InfluxDB."""
import csv
import io
import urllib.request

import settings
from tiers import Record


def _query(flux):
    request = urllib.request.Request(
        f"{settings.INFLUX_URL}/api/v2/query?org=helios", data=flux.encode(),
        headers={"Authorization": f"Token {settings.INFLUX_TOKEN}",
                 "Content-Type": "application/vnd.flux", "Accept": "application/csv"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        return reply.read().decode()


def health_days(days: int = 14):
    """Daily health numbers, such as steps and hours of sleep, for the last `days` days."""
    days = max(1, min(int(days), 365))
    text = _query(f'''
from(bucket: "health")
  |> range(start: -{days}d)
  |> filter(fn: (r) => r._measurement == "daily")
  |> keep(columns: ["_time", "_field", "_value"])
  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")
  |> sort(columns: ["_time"], desc: true)''')
    for row in csv.DictReader(io.StringIO(text.strip())):
        numbers = {k: float(v) for k, v in row.items() if k and v and k not in ("result", "table", "_time")}
        yield Record(settings.HEALTH_TIER, {"date": row["_time"][:10], **numbers})
