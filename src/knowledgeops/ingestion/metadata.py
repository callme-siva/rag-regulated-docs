"""Metadata validation for ingestion."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator, model_validator

SECTORS = frozenset({"banking", "telecom", "insurance"})


class DocumentMetadata(BaseModel):
    doc_id: str
    version: str = "1.0"
    content_label: str = Field(default="SYNTHETIC")  # OFFICIAL, SYNTHETIC, MAPPING
    title: str
    sector: str = "banking"
    language: str = "en"
    effective_from: date
    effective_to: date | None = None
    applies_from: date | None = None
    publication_date: date | None = None
    allowed_roles: list[str] = Field(default_factory=list)
    supersedes: str | None = None

    # ADR-0013: sector precedence and freshness. Defaults keep banking unchanged.
    kind: str | None = None
    precedence: int = 0
    scope: list[str] | None = None
    policy: str | None = None
    incident: str | None = None
    published: datetime | None = None

    # Required for OFFICIAL
    source_url: str | None = None
    celex: str | None = None
    bwb_id: str | None = None  # Dutch statutes (wetten.overheid.nl) have a BWB id, not a CELEX
    retrieved_on: date | None = None

    @field_validator("content_label")
    @classmethod
    def validate_content_label(cls, v: str) -> str:
        v_upper = v.upper()
        if v_upper not in {"OFFICIAL", "SYNTHETIC", "MAPPING"}:
            raise ValueError(
                f"Invalid content_label: {v}. Must be OFFICIAL, SYNTHETIC, or MAPPING."
            )
        return v_upper

    @field_validator("sector")
    @classmethod
    def validate_sector(cls, v: str) -> str:
        if v not in SECTORS:
            raise ValueError(f"Unknown sector: {v}. Must be one of {sorted(SECTORS)}.")
        return v

    @field_validator("language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        v_lower = v.lower()
        if v_lower not in {"en", "nl"}:
            raise ValueError(f"Language must be 'en' or 'nl', got {v}")
        return v_lower

    @model_validator(mode="after")
    def validate_dates_and_official(self) -> "DocumentMetadata":
        if self.effective_to is not None and self.effective_to <= self.effective_from:
            raise ValueError("effective_to must be after effective_from")

        if self.content_label == "OFFICIAL":
            missing: list[str] = []
            if not self.source_url:
                missing.append("source_url")
            if not self.celex and not self.bwb_id:
                missing.append("celex or bwb_id")
            if not self.retrieved_on:
                missing.append("retrieved_on")
            if not self.effective_from:
                missing.append("effective_from")

            if missing:
                raise ValueError(f"OFFICIAL documents require {', '.join(missing)}")

        return self
