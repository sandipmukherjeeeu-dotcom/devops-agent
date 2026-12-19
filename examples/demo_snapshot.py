"""Print synthetic test evidence: no real infrastructure access."""
import json
from datetime import datetime, timezone
print(json.dumps({"asset":"demo-kubernetes","kind":"kubernetes",
                  "observed_at":datetime.now(timezone.utc).isoformat(),
                  "metrics":{"cpu_percent":72,"memory_percent":89,"unhealthy_workloads":2}},indent=2))
