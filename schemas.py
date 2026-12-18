from datetime import date, datetime, timezone
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

Phone = Annotated[
    str,
    StringConstraints(pattern=r"^\+[1-9][0-9]{6,14}$"),
]

Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=200,
    ),
]


class ORMResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PlanResponse(ORMResponse):
    id: int
    name: str
    visits_limit: int | None
    duration_days: int
    price: int


class ClientCreate(BaseModel):
    name: Name
    phone: Phone


class ClientResponse(ORMResponse):
    id: int
    name: str
    phone: str


class MembershipCreate(BaseModel):
    plan_id: int


class MembershipResponse(ORMResponse):
    id: int
    client_id: int
    plan_id: int
    starts_on: date
    expires_on: date
    remaining_visits: int | None


class ClientDetail(ClientResponse):
    active_membership: MembershipResponse | None


class VisitResponse(ORMResponse):
    id: int
    membership_id: int
    visited_at: datetime

    @field_validator("visited_at")
    @classmethod
    def add_utc_timezone(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class VisitCreated(VisitResponse):
    remaining_visits: int | None