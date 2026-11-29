import asyncio
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.deps import get_app_settings
from app.core.config import Settings
from app.core.security import create_access_token
from app.db.session import get_db_session
from app.main import create_app
from app.models.company import Company
from app.models.federation import Federation
from app.models.legal_entity import LegalEntity
from tests.factories import create_user

BANK_ACCOUNTS_PATH = "/bank_accounts"
ACCOUNT_DETAILS = {
    "name": "Operating account",
    "bik": "044525225",
    "bank_name": "Test bank",
    "bank_address": "Test address",
    "correspondent_account": "30101810400000000225",
    "settlement_account": "40702810000000000001",
    "currency": "RUB",
}


@pytest_asyncio.fixture
async def bank_account_company(db_session: AsyncSession) -> Company:
    owner = await create_user(db_session, email="bank-account-owner@example.com")
    federation = Federation(name="Bank accounts federation", created_by_id=owner.id)
    db_session.add(federation)
    await db_session.flush()

    company = Company(
        name="Bank accounts company",
        federation_id=federation.id,
        created_by_id=owner.id,
    )
    db_session.add(company)
    await db_session.commit()
    return company


@pytest_asyncio.fixture
async def bank_account_legal_entity_ids(
    db_session: AsyncSession, bank_account_company: Company
) -> tuple[str, str]:
    first = LegalEntity(name="First entity", company_id=bank_account_company.id)
    second = LegalEntity(name="Second entity", company_id=bank_account_company.id)
    db_session.add_all([first, second])
    await db_session.commit()
    return str(first.id), str(second.id)


@pytest_asyncio.fixture
async def bank_account_client(
    bank_account_company: Company, test_engine: AsyncEngine, test_settings: Settings
) -> AsyncIterator[AsyncClient]:
    session_factory = async_sessionmaker(test_engine, expire_on_commit=False)

    async def get_test_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_db_session] = get_test_session
    app.dependency_overrides[get_app_settings] = lambda: test_settings
    token = create_access_token(
        subject=str(bank_account_company.created_by_id), settings=test_settings
    )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url=f"http://testserver{test_settings.api_prefix}",
        headers={"Authorization": f"Bearer {token}"},
    ) as client:
        yield client


async def test_bank_account_http_creates_reads_lists_updates_and_deletes(
    bank_account_client: AsyncClient, bank_account_legal_entity_ids: tuple[str, str]
) -> None:
    client = bank_account_client
    legal_entity_id, other_legal_entity_id = bank_account_legal_entity_ids
    payload = {**ACCOUNT_DETAILS, "legal_entity_id": legal_entity_id}
    response = await client.post(BANK_ACCOUNTS_PATH, json=payload)
    assert response.status_code == 201
    account = response.json()
    assert {key: account[key] for key in payload} == payload
    assert account["comment"] is None
    assert account["is_primary"] is False
    account_path = f"{BANK_ACCOUNTS_PATH}/{account['id']}"

    loaded = await client.get(account_path)
    assert loaded.status_code == 200
    assert loaded.json() == account
    listing = await client.get(
        BANK_ACCOUNTS_PATH, params={"legal_entity_id": legal_entity_id}
    )
    assert listing.status_code == 200
    assert listing.json() == [account]
    other_listing = await client.get(
        BANK_ACCOUNTS_PATH, params={"legal_entity_id": other_legal_entity_id}
    )
    assert other_listing.status_code == 200
    assert other_listing.json() == []

    updated_details = {
        **ACCOUNT_DETAILS,
        "name": "Reserve account",
        "currency": "USD",
        "comment": "For invoices",
    }
    updated = await client.patch(account_path, json=updated_details)
    assert updated.status_code == 200
    updated_account = updated.json()
    assert updated_account["id"] == account["id"]
    assert updated_account["legal_entity_id"] == legal_entity_id
    assert {key: updated_account[key] for key in updated_details} == updated_details
    assert (await client.get(account_path)).json() == updated_account

    deleted = await client.delete(account_path)
    assert deleted.status_code == 200
    assert deleted.json() == {"message": "Счет удален"}
    assert (await client.get(account_path)).status_code == 404
    listing = await client.get(
        BANK_ACCOUNTS_PATH, params={"legal_entity_id": legal_entity_id}
    )
    assert listing.status_code == 200
    assert listing.json() == []


async def test_bank_account_http_keeps_one_primary_per_legal_entity(
    bank_account_client: AsyncClient, bank_account_legal_entity_ids: tuple[str, str]
) -> None:
    client = bank_account_client
    legal_entity_id, other_legal_entity_id = bank_account_legal_entity_ids
    account_ids: list[str] = []
    for owner_id, name in (
        (legal_entity_id, "First account"),
        (legal_entity_id, "Second account"),
        (other_legal_entity_id, "Other entity account"),
    ):
        created = await client.post(
            BANK_ACCOUNTS_PATH,
            json={**ACCOUNT_DETAILS, "legal_entity_id": owner_id, "name": name},
        )
        assert created.status_code == 201
        account_ids.append(created.json()["id"])
    first_id, second_id, other_id = account_ids

    for account_id in (first_id, other_id, second_id):
        selected = await client.patch(f"{BANK_ACCOUNTS_PATH}/{account_id}/primary")
        assert selected.status_code == 200
        assert selected.json()["id"] == account_id
        assert selected.json()["is_primary"] is True

    listing = await client.get(
        BANK_ACCOUNTS_PATH, params={"legal_entity_id": legal_entity_id}
    )
    assert listing.status_code == 200
    assert {item["id"]: item["is_primary"] for item in listing.json()} == {
        first_id: False,
        second_id: True,
    }
    assert (await client.get(f"{BANK_ACCOUNTS_PATH}/{other_id}")).json()["is_primary"]

    selections = await asyncio.wait_for(
        asyncio.gather(
            client.patch(f"{BANK_ACCOUNTS_PATH}/{first_id}/primary"),
            client.patch(f"{BANK_ACCOUNTS_PATH}/{second_id}/primary"),
        ),
        timeout=10,
    )
    assert [response.status_code for response in selections] == [200, 200]
    listing = await client.get(
        BANK_ACCOUNTS_PATH, params={"legal_entity_id": legal_entity_id}
    )
    assert listing.status_code == 200
    assert {item["id"] for item in listing.json()} == {first_id, second_id}
    assert sum(item["is_primary"] for item in listing.json()) == 1


async def test_bank_account_http_returns_404_for_missing_account_or_legal_entity(
    bank_account_client: AsyncClient,
) -> None:
    client = bank_account_client
    missing_id = str(uuid4())
    account_path = f"{BANK_ACCOUNTS_PATH}/{missing_id}"
    responses = (
        await client.post(
            BANK_ACCOUNTS_PATH,
            json={**ACCOUNT_DETAILS, "legal_entity_id": missing_id},
        ),
        await client.get(account_path),
        await client.patch(account_path, json=ACCOUNT_DETAILS),
        await client.delete(account_path),
        await client.patch(f"{account_path}/primary"),
    )
    assert [response.status_code for response in responses] == [404] * len(responses)


async def test_bank_account_http_validates_id_and_bank_details(
    bank_account_client: AsyncClient, bank_account_legal_entity_ids: tuple[str, str]
) -> None:
    client = bank_account_client
    legal_entity_id, _ = bank_account_legal_entity_ids
    invalid_id = await client.get(f"{BANK_ACCOUNTS_PATH}/invalid-uuid")
    assert invalid_id.status_code == 422
    assert invalid_id.json()["detail"][0]["loc"] == ["path", "bank_account_id"]

    invalid_bik = await client.post(
        BANK_ACCOUNTS_PATH,
        json={**ACCOUNT_DETAILS, "legal_entity_id": legal_entity_id, "bik": "123"},
    )
    assert invalid_bik.status_code == 422
    assert invalid_bik.json()["detail"][0]["loc"] == ["body", "bik"]


async def test_bank_account_http_requires_authentication(
    bank_account_client: AsyncClient,
) -> None:
    del bank_account_client.headers["Authorization"]
    response = await bank_account_client.get(f"{BANK_ACCOUNTS_PATH}/{uuid4()}")
    assert response.status_code == 401
