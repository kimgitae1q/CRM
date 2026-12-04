from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_bank_account_service, get_current_user
from app.core.exceptions import NotFoundError
from app.models.user import User
from app.schemas.bank_account import (
    BankAccountCreateRequest,
    BankAccountResponse,
    BankAccountUpdateRequest,
)
from app.schemas.common import MessageResponse
from app.services.bank_accounts import BankAccountService

router = APIRouter(prefix="/bank_accounts", tags=["bank_accounts"])


@router.get("/{bank_account_id}", response_model=BankAccountResponse)
async def get_bank_account(
    bank_account_id: UUID,
    _: User = Depends(get_current_user),
    bank_account_service: BankAccountService = Depends(get_bank_account_service),
) -> BankAccountResponse:
    try:
        bank_account = await bank_account_service.get(bank_account_id)
    except NotFoundError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=error.detail)
    return BankAccountResponse.model_validate(bank_account)


@router.get("", response_model=list[BankAccountResponse])
async def get_bank_accounts_by_legal_entity(
    legal_entity_id: UUID,
    _: User = Depends(get_current_user),
    bank_account_service: BankAccountService = Depends(get_bank_account_service),
) -> list[BankAccountResponse]:
    bank_accounts = await bank_account_service.list_by_legal_entity(legal_entity_id)
    return [BankAccountResponse.model_validate(account) for account in bank_accounts]


@router.post(
    "", response_model=BankAccountResponse, status_code=status.HTTP_201_CREATED
)
async def create_bank_account(
    payload: BankAccountCreateRequest,
    _: User = Depends(get_current_user),
    bank_account_service: BankAccountService = Depends(get_bank_account_service),
) -> BankAccountResponse:
    bank_account = await bank_account_service.create(
        name=payload.name,
        legal_entity_id=payload.legal_entity_id,
        bik=payload.bik,
        bank_name=payload.bank_name,
        bank_address=payload.bank_address,
        correspondent_account=payload.correspondent_account,
        settlement_account=payload.settlement_account,
        currency=payload.currency,
        comment=payload.comment,
    )
    return BankAccountResponse.model_validate(bank_account)


@router.patch("/{bank_account_id}", response_model=BankAccountResponse)
async def update_bank_account(
    bank_account_id: UUID,
    payload: BankAccountUpdateRequest,
    _: User = Depends(get_current_user),
    bank_account_service: BankAccountService = Depends(get_bank_account_service),
) -> BankAccountResponse:
    bank_account = await bank_account_service.update(
        bank_account_id=bank_account_id,
        name=payload.name,
        bik=payload.bik,
        bank_name=payload.bank_name,
        bank_address=payload.bank_address,
        correspondent_account=payload.correspondent_account,
        settlement_account=payload.settlement_account,
        currency=payload.currency,
        comment=payload.comment,
    )
    return BankAccountResponse.model_validate(bank_account)


@router.delete("/{bank_account_id}", response_model=MessageResponse)
async def delete_bank_account(
    bank_account_id: UUID,
    _: User = Depends(get_current_user),
    bank_account_service: BankAccountService = Depends(get_bank_account_service),
) -> MessageResponse:
    await bank_account_service.delete(bank_account_id)
    return MessageResponse(message="Счет удален")


@router.patch("/{bank_account_id}/primary", response_model=BankAccountResponse)
async def set_primary_bank_account(
    bank_account_id: UUID,
    _: User = Depends(get_current_user),
    bank_account_service: BankAccountService = Depends(get_bank_account_service),
) -> BankAccountResponse:
    bank_account = await bank_account_service.set_primary(bank_account_id)
    return BankAccountResponse.model_validate(bank_account)
