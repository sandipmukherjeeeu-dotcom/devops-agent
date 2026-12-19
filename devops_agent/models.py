from datetime import datetime, timezone
from enum import Enum
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Asset = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,62}$")]
Percent = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
Count = Annotated[int, Field(ge=0, le=100000000)]
NonNegative = Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Kind(str, Enum):
    linux = "linux"
    aws = "aws"
    azure = "azure"
    gcp = "gcp"
    kubernetes = "kubernetes"
    docker = "docker"
    proxmox = "proxmox"
    cicd = "cicd"
    terraform = "terraform"
    database = "database"

class Metrics(Strict):
    cpu_percent: Percent | None = None
    memory_percent: Percent | None = None
    disk_percent: Percent | None = None
    uptime_seconds: NonNegative | None = None
    unhealthy_workloads: Count | None = None
    failed_jobs: Count | None = None
    total_jobs: Count | None = None
    planned_creates: Count | None = None
    planned_updates: Count | None = None
    planned_deletes: Count | None = None
    replica_lag_seconds: NonNegative | None = None
    backup_age_hours: NonNegative | None = None
    monthly_cost_usd: NonNegative | None = None
    monthly_budget_usd: NonNegative | None = None

    @model_validator(mode="after")
    def coherence(self):
        if all(x is None for x in self.model_dump().values()):
            raise ValueError("at least one metric is required")
        if self.failed_jobs is not None and self.total_jobs is not None and self.failed_jobs > self.total_jobs:
            raise ValueError("failed_jobs cannot exceed total_jobs")
        return self

class Snapshot(Strict):
    asset: Asset
    kind: Kind
    observed_at: datetime
    metrics: Metrics

    @field_validator("observed_at")
    @classmethod
    def check_time(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at must include timezone")
        from datetime import timedelta
        if value > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError("observed_at is too far in the future")
        return value.astimezone(timezone.utc)

class Task(str, Enum):
    health = "health"
    workloads = "workloads"
    pipeline = "pipeline"
    change_review = "change_review"
    database = "database"
    cost = "cost"
    overview = "overview"

class RunRequest(Strict):
    task: Task = Task.overview
    asset: Asset = "local"
    ai_summary: bool = False

class AskRequest(Strict):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=400)]
    asset: Asset = "local"
    ai_summary: bool = False

class Decision(Strict):
    approve: bool
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]

class PlanRequest(Strict):
    run_id: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
    finding_code: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{1,64}$")]
