from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.bank_account import BankAccount
from app.repositories.bank_accounts import BankAccountRepository
from app.repositories.legal_entities import LegalEntityRepository


class BankAccountService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.bank_account_repository = BankAccountRepository(session)
        self.legal_entity_repository = LegalEntityRepository(session)

    async def create(
        self,
        name: str,
        legal_entity_id: UUID,
        bik: str,
        bank_name: str,
        bank_address: str,
        correspondent_account: str,
        settlement_account: str,
        currency: str,
        comment: str | None = None,
    ) -> BankAccount:
        legal_entity = await self.legal_entity_repository.get(legal_entity_id)
        if legal_entity is None or legal_entity.deleted_at is not None:
            raise NotFoundError("Юр лицо не найдено")

        bank_account = BankAccount(
            name=name,
            legal_entity_id=legal_entity_id,
            bik=bik,
            bank_name=bank_name,
            bank_address=bank_address,
            correspondent_account=correspondent_account,
            settlement_account=settlement_account,
            currency=currency,
            comment=comment,
        )
        await self.bank_account_repository.create(bank_account)
        await self.session.commit()
        await self.session.refresh(bank_account)
        return bank_account

    async def get(self, bank_account_id: UUID) -> BankAccount:
        bank_account = await self.bank_account_repository.get(bank_account_id)
        if not bank_account:
            raise NotFoundError("Счет не найден")
        return bank_account

    async def list_by_legal_entity(self, bank_account_id: UUID) -> list[BankAccount]:
        return await self.bank_account_repository.list_by_legal_entity(bank_account_id)

    async def update(
        self,
        name: str,
        bank_account_id: UUID,
        bik: str,
        bank_name: str,
        bank_address: str,
        correspondent_account: str,
        settlement_account: str,
        currency: str,
        comment: str | None = None,
    ) -> BankAccount:
        bank_account = await self.bank_account_repository.update(
            bank_account_id,
            name=name,
            bik=bik,
            bank_name=bank_name,
            bank_address=bank_address,
            correspondent_account=correspondent_account,
            settlement_account=settlement_account,
            currency=currency,
            comment=comment,
        )
        if bank_account is None:
            raise NotFoundError("Счет не найден")

        await self.session.commit()
        await self.session.refresh(bank_account)
        return bank_account

    async def delete(self, bank_account_id: UUID) -> None:
        deleted = await self.bank_account_repository.delete(bank_account_id)
        if not deleted:
            raise NotFoundError("Счет не найден")
        await self.session.commit()

    async def set_primary(self, bank_account_id: UUID) -> BankAccount:
        bank_account = await self.bank_account_repository.set_primary(bank_account_id)
        if bank_account is None:
            raise NotFoundError("Счет не найден")
        await self.session.commit()
        await self.session.refresh(bank_account)
        return bank_account
