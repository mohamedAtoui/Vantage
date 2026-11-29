"""Source provenance describes reported claims, not independent financial audits."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator


class SourceEvidence(BaseModel):
    source: str
    source_url: HttpUrl | None = None
    source_record: str | None = None
    evidence_status: Literal["unverified_seed", "verified_source"] = "unverified_seed"
    source_published_on: date | None = None
    source_accessed_on: date | None = None
    source_date_note: str | None = None
    source_attribution: str | None = None
    reported_outcomes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_provenance(self):
        if self.evidence_status == "verified_source" and self.source_url is None:
            raise ValueError("A verified case requires a source URL")
        if (
            self.source_published_on is not None
            and self.source_accessed_on is not None
            and self.source_published_on > self.source_accessed_on
        ):
            raise ValueError("Publication cannot follow the recorded access date")
        return self
