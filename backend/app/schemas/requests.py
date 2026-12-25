from typing import Literal

from pydantic import BaseModel, Field, field_validator

from backend.app.ai import abusive


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def trim_email(cls, value):
        return value.strip()


class Signup(Credentials):
    name: str = Field(min_length=1, max_length=32)

    @field_validator("name")
    @classmethod
    def name_check(cls, value):
        value = " ".join(value.split())
        if not value or abusive(value) or any(c in value for c in "<>"):
            raise ValueError("Choose another display name.")
        return value


class Prediction(BaseModel):
    innings: int = Field(ge=1, le=2, strict=True)
    over: int = Field(ge=1, le=20, strict=True)
    bucket: Literal["0-5", "6-10", "11+"]
    game: int | None = Field(default=None, ge=1, strict=True)


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=300, pattern=r"\S")


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=200, pattern=r"\S")


class Simulation(BaseModel):
    outcome: Literal["0", "1", "2", "3", "4", "6", "W", "Wd", "Nb"] = "1"
