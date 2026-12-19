from datetime import datetime, timezone
import psutil
from .models import Snapshot, Metrics, Kind

def local_snapshot() -> Snapshot:
    # The runtime's own resource view only; containers may report host-level values.
    return Snapshot(asset="local", kind=Kind.linux,
        observed_at=datetime.now(timezone.utc), metrics=Metrics(
            cpu_percent=psutil.cpu_percent(interval=0.2),
            memory_percent=psutil.virtual_memory().percent,
            disk_percent=psutil.disk_usage("/").percent,
            uptime_seconds=max(0, datetime.now(timezone.utc).timestamp()-psutil.boot_time())))
