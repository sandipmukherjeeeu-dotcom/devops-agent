from typing import Annotated, Literal
from pydantic import BaseModel, Field, ConfigDict, StringConstraints, model_validator

Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]
Long = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Sha = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{40}$")]

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Ticket(Strict):
    title: Short
    requirement: Long
    acceptance: list[Long] = Field(min_length=1, max_length=10)
    mode: Literal["demo", "project"] = "project"
    ai_advice: bool = False
    require_ci: bool = False

class Development(Strict):
    commit: Sha
    change_summary: Long

class QA(Strict):
    commit: Sha
    ci_reference: Short
    passed: int = Field(ge=0, le=100000)
    failed: int = Field(ge=0, le=100000)
    reviewed_acceptance: bool
    notes: Long
    @model_validator(mode="after")
    def total(self):
        if self.passed + self.failed < 1:
            raise ValueError("at least one test outcome is required")
        return self

class Release(Strict):
    notes: Long
    rollback_plan: Long

class Decision(Strict):
    approve: bool
    note: Long
