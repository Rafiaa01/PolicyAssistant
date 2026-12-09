from datetime import date

from pydantic import BaseModel, Field, field_validator


class PolicyQuestion(BaseModel):
    policy_family: str
    policy_date: date


class AskRequest(BaseModel):
    user_id: str = Field(min_length=1)
    question: str = Field(min_length=1)

    @field_validator("user_id", "question")
    @classmethod
    def validate_non_empty_strings(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty or contain only spaces.")

        return value

class PolicySource(BaseModel):
    document_id: str
    version: str
    section: str


class AskResponse(BaseModel):
    answer: str
    policy_family: str | None = None
    policy_date: date | None = None
    sources: list[PolicySource] = Field(default_factory=list)