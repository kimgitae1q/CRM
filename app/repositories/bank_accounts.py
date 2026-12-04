from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bank_account import BankAccount
from app.models.legal_entity import LegalEntity
from app.repositories.common import active


class BankAccountRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, bank_account: BankAccount) -> BankAccount:
        self.session.add(bank_account)
        await self.session.flush()
        await self.session.refresh(bank_account)
        return bank_account

    async def get(self, bank_account_id: UUID) -> BankAccount | None:
        query = (
            active(select(BankAccount), BankAccount)
            .where(BankAccount.id == bank_account_id)
            .execution_options(populate_existing=True)
        )
        return await self.session.scalar(query)

    async def list_by_legal_entity(self, legal_entity_id: UUID) -> list[BankAccount]:
        query = active(select(BankAccount), BankAccount).where(
            BankAccount.legal_entity_id == legal_entity_id
        )
        result = await self.session.scalars(query)
        return list(result.unique())

    async def update(
        self,
        bank_account_id: UUID,
        *,
        name: str,
        bik: str,
        bank_name: str,
        bank_address: str,
        correspondent_account: str,
        settlement_account: str,
        currency: str,
        comment: str | None,
    ) -> BankAccount | None:
        query = (
            active(select(BankAccount), BankAccount)
            .where(BankAccount.id == bank_account_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        bank_account = await self.session.scalar(query)
        if bank_account is None:
            return None

        bank_account.name = name
        bank_account.bik = bik
        bank_account.bank_name = bank_name
        bank_account.bank_address = bank_address
        bank_account.correspondent_account = correspondent_account
        bank_account.settlement_account = settlement_account
        bank_account.currency = currency
        bank_account.comment = comment
        await self.session.flush()
        await self.session.refresh(bank_account)
        return bank_account

    async def delete(self, bank_account_id: UUID) -> bool:
        query = (
            active(select(BankAccount), BankAccount)
            .where(BankAccount.id == bank_account_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        bank_account = await self.session.scalar(query)
        if bank_account is None:
            return False

        bank_account.deleted_at = datetime.now(UTC)
        bank_account.is_primary = False
        await self.session.flush()
        return True

    async def set_primary(self, bank_account_id: UUID) -> BankAccount | None:
        bank_account = await self.get(bank_account_id)
        if bank_account is None:
            return None

        owner_query = (
            select(LegalEntity)
            .where(LegalEntity.id == bank_account.legal_entity_id)
            .with_for_update()
        )
        await self.session.scalar(owner_query)

        query = (
            select(BankAccount)
            .where(BankAccount.legal_entity_id == bank_account.legal_entity_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        result = await self.session.scalars(query)
        accounts = list(result)
        if bank_account not in accounts or bank_account.deleted_at is not None:
            return None

        for account in accounts:
            account.is_primary = account.id == bank_account_id

        await self.session.flush()
        await self.session.refresh(bank_account)
        return bank_account
