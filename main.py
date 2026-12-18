from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from db.models import Client, Membership, Plan, Visit
from schemas import (ClientCreate, ClientDetail, ClientResponse,
                         MembershipCreate, MembershipResponse, Phone,
                         PlanResponse, VisitCreated, VisitResponse)
from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import or_, select, text
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from db.session import Base, create_session_factory, create_sqlite_engine

PLANS = [
    dict(id=1, name="Разовое", visits_limit=1, duration_days=7, price=1000),
    dict(id=2, name="8 занятий", visits_limit=8, duration_days=30, price=6000),
    dict(id=3, name="Безлимит", visits_limit=None, duration_days=30, price=9000),
]

def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def get_client_or_404(session: Session, client_id: int) -> Client:
    client = session.get(Client, client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    return client


def get_active_membership(
    session: Session, client_id: int, today: date
) -> Membership | None:
    statement = select(Membership).where(
        Membership.client_id == client_id,
        Membership.starts_on <= today,
        Membership.expires_on >= today,
        or_(
            Membership.remaining_visits.is_(None),
            Membership.remaining_visits > 0,
        ),
    )
    return session.scalar(statement.order_by(Membership.id.desc()).limit(1))


def create_app(database_url: str = "sqlite:///./fitness.db") -> FastAPI:
    engine = create_sqlite_engine(database_url)
    session_factory = create_session_factory(engine)

    def get_session() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    SessionDep = Annotated[Session, Depends(get_session)]

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            Base.metadata.create_all(engine)
            with session_factory.begin() as session:
                session.execute(
                    insert(Plan).values(PLANS).on_conflict_do_nothing(
                        index_elements=["id"]
                    )
                )
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="Pulsea - API абонементов(тестовая задача)", lifespan=lifespan)

    @app.get("/plans", response_model=list[PlanResponse])
    def list_plans(session: SessionDep):
        return list(session.scalars(select(Plan).order_by(Plan.id)))


    @app.post(
        "/clients", response_model=ClientResponse, status_code=status.HTTP_201_CREATED
    )
    def create_client(payload: ClientCreate, session: SessionDep):
        client = Client(name=payload.name, phone=payload.phone)
        session.add(client)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(
                status_code=409, detail="Клиент с таким телефоном уже существует"
            ) from exc
        return client


    @app.get("/clients", response_model=list[ClientResponse])
    def find_clients(phone: Annotated[Phone, Query()], session: SessionDep):
        return list(session.scalars(select(Client).where(Client.phone == phone)))


    @app.get("/clients/{client_id}", response_model=ClientDetail)
    def get_client(client_id: int, session: SessionDep):
        client = get_client_or_404(session, client_id)
        membership = get_active_membership(session, client_id, utc_now().date())
        return ClientDetail(
            id=client.id,
            name=client.name,
            phone=client.phone,
            active_membership=(
                MembershipResponse.model_validate(membership)
                if membership is not None
                else None
            ),
        )


    @app.post(
        "/clients/{client_id}/memberships",
        response_model=MembershipResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def buy_membership(
        client_id: int, payload: MembershipCreate, session: SessionDep
    ):
        session.execute(text("BEGIN IMMEDIATE"))
        get_client_or_404(session, client_id)
        plan = session.get(Plan, payload.plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail="Тариф не найден")

        today = utc_now().date()
        if get_active_membership(session, client_id, today) is not None:
            raise HTTPException(
                status_code=409, detail="У клиента уже есть активный абонемент"
            )

        membership = Membership(
            client_id=client_id,
            plan_id=plan.id,
            starts_on=today,
            expires_on=today + timedelta(days=plan.duration_days),
            remaining_visits=plan.visits_limit,
        )
        session.add(membership)
        session.commit()
        return membership

    @app.post(
        "/clients/{client_id}/visits",
        response_model=VisitCreated,
        status_code=status.HTTP_201_CREATED,
    )
    def register_visit(client_id: int, session: SessionDep):
        session.execute(text("BEGIN IMMEDIATE"))
        get_client_or_404(session, client_id)
        now = utc_now()
        membership = get_active_membership(session, client_id, now.date())
        if membership is None:
            raise HTTPException(status_code=400, detail="Нет активного абонемента")

        if membership.remaining_visits is not None:
            membership.remaining_visits -= 1

        visit = Visit(
            membership_id=membership.id,
        )
        session.add(visit)
        session.commit()
        return VisitCreated(
            id=visit.id,
            membership_id=visit.membership_id,
            visited_at=visit.visited_at,
            remaining_visits=membership.remaining_visits,
        )

    @app.get("/clients/{client_id}/visits", response_model=list[VisitResponse])
    def list_visits(client_id: int, session: SessionDep):
        get_client_or_404(session, client_id)
        statement = (
            select(Visit)
            .join(Membership, Visit.membership_id == Membership.id)
            .where(Membership.client_id == client_id)
            .order_by(Visit.visited_at.desc(), Visit.id.desc())
        )
        return list(session.scalars(statement))

    return app


app = create_app()
