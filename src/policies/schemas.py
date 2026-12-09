
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class PolicyApplicability(BaseModel):
    offices: list[str]
    employment_types: list[str]


class PolicyAmendment(BaseModel):
    document_id: str
    version: str
    sections_replaced: list[str] = Field(default_factory=list)


class PolicyDocument(BaseModel):
    document_id: str
    policy_family: str
    document_type: Literal["policy", "office_addendum"]

    version: str

    effective_from: date
    effective_to: date | None = None

    supersedes: str | None = None

    applies_to: PolicyApplicability

    sections: list[str]

    file_path: str

    amends: PolicyAmendment | None = None

    @model_validator(mode="after")
    def validate_dates_and_amendment(self):
        if (
            self.effective_to is not None
            and self.effective_to <= self.effective_from
        ):
            raise ValueError(
                "effective_to must be later than effective_from"
            )

        if self.document_type == "office_addendum" and self.amends is None:
            raise ValueError(
                "Office addendum must specify the policy it amends"
            )

        if self.document_type == "policy" and self.amends is not None:
            raise ValueError(
                "A normal policy cannot contain amendment metadata"
            )

        return self


class PolicyMetadataStore(BaseModel):
    documents: list[PolicyDocument] = Field(default_factory=list)
