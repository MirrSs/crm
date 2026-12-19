from fastapi import APIRouter, Depends, status, Query, HTTPException
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from db.postgres.db import get_session
from fastapi import Security
from services.auth_service import AuthService
from db.transaction import transaction
from schemas.pagination_schema import Pagination
from schemas.lead_schema import (
    CreateLeadSchema,
    LeadSchema,
    FilterLeadSchema,
    ListLeadSchema,
    LeadConvertRequest,
    LeadConvertResponse,
)
from schemas.deal_schema import CreateDealSchema
from managers.lead_manager import LeadManager
from managers.deal_manager import DealManager
from managers.company_manager import CompanyManager
from managers.contact_manager import ContactManager
from models.lead_model import Lead
from models.company_model import Company
from models.contact_model import Contact
from models.deal_model import Deal
from services.history_service import HistoryService


lead_router = APIRouter(tags=["leads"])


@lead_router.get("/leads/{lead_id}/", response_model=LeadSchema)
async def get_lead(
    lead_id: int,
    user = Security(AuthService.get_current_user, scopes=["leads"]),
    session: AsyncSession = Depends(get_session)
) -> LeadSchema:
    obj = await LeadManager.retrieve(id=lead_id, session=session)
    if getattr(obj, "account_id", None) != user.account_id:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Object not found")
    return obj


@lead_router.get("/leads/", response_model=ListLeadSchema)
async def get_leads_list(
    page: int = Query(1, ge=1),
    limit: int = Query(10, le=100),
    id: Optional[int] = Query(None),
    email: Optional[str] = Query(None),
    phone: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    account_id: Optional[int] = Query(None),
    owner_user_id: Optional[int] = Query(None),
    user = Security(AuthService.get_current_user, scopes=["leads"]),
    session: AsyncSession = Depends(get_session),
) -> ListLeadSchema:
    filters = FilterLeadSchema(
        id=id,
        email=email,
        phone=phone,
        source=source,
        status=status,
        account_id=account_id,
        owner_user_id=owner_user_id,
    )
    filter_params = filters.model_dump(exclude_none=True, exclude_unset=True)
    filter_params["account_id"] = user.account_id
    if (user.role or "").lower() == "worker":
        filter_params["owner_user_id"] = user.id
    result = await LeadManager.paginate_list(
        where=tuple(getattr(Lead, key) == value for key, value in filter_params.items()),
        page=page,
        limit=limit,
        session=session,
    )
    return ListLeadSchema(
        pagination=Pagination(
            limit=result.get("limit"),
            page=result.get("page"),
            total=result.get("total"),
        ),
        leads=result.get("items"),
    )


@lead_router.post(
    "/leads/",
    response_model=LeadSchema,
    status_code=status.HTTP_201_CREATED,
)
async def create_lead(
    lead: CreateLeadSchema,
    user = Security(AuthService.get_current_user, scopes=["leads"]),
    session: AsyncSession = Depends(get_session)
) -> LeadSchema:
    async with transaction(session):
        data = lead.model_dump(exclude_unset=True)
        data["account_id"] = user.account_id
        response = await LeadManager.create(input_data=data, session=session)
    return response


@lead_router.patch("/leads/{lead_id}/", response_model=LeadSchema)
async def update_lead(
    lead_id: int,
    lead: LeadSchema,
    user = Security(AuthService.get_current_user, scopes=["leads"]),
    session: AsyncSession = Depends(get_session),
):
    async with transaction(session):
        obj = await LeadManager.retrieve(id=lead_id, session=session)
        if getattr(obj, "account_id", None) != user.account_id:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Object not found")
        return await LeadManager.update(
            session=session,
            pk=lead_id,
            input_data=lead.model_dump(exclude_unset=True),
        )


@lead_router.delete("/leads/{lead_id}/", status_code=status.HTTP_200_OK)
async def delete_lead(
    lead_id: int,
    user = Security(AuthService.get_current_user, scopes=["leads"]),
    session: AsyncSession = Depends(get_session),
):
    async with transaction(session):
        obj = await LeadManager.retrieve(id=lead_id, session=session)
        if getattr(obj, "account_id", None) != user.account_id:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Object not found")
        return await LeadManager.delete(id=lead_id, session=session)


@lead_router.post(
    "/leads/{lead_id}/convert/",
    response_model=LeadConvertResponse,
    status_code=status.HTTP_201_CREATED,
)
async def convert_lead(
    lead_id: int,
    payload: LeadConvertRequest,
    user = Security(AuthService.get_current_user, scopes=["leads", "deals"]),
    session: AsyncSession = Depends(get_session),
) -> LeadConvertResponse:
    async with transaction(session):
        lead = await LeadManager.retrieve(id=lead_id, session=session)
        if getattr(lead, "account_id", None) != user.account_id:
            raise HTTPException(status_code=404, detail="Object not found")
        if getattr(lead, "converted_deal_id", None) is not None:
            raise HTTPException(status_code=400, detail="Lead already converted")

        # Find or create company by company_name within account
        company_id = None
        if lead.company_name:
            stmt = select(Company).where(
                and_(Company.account_id == lead.account_id, Company.name == lead.company_name)
            )
            res = await session.execute(stmt)
            company = res.scalars().first()
            if company is None:
                company = await CompanyManager.create(
                    input_data={
                        "name": lead.company_name,
                        "account_id": lead.account_id,
                        "owner_user_id": payload.owner_user_id or user.id,
                    },
                    session=session,
                )
            company_id = company.id

        # Find or create contact by email within account
        contact_id = None
        if lead.email:
            stmt = select(Contact).where(
                and_(Contact.account_id == lead.account_id, Contact.email == lead.email)
            )
            res = await session.execute(stmt)
            contact = res.scalars().first()
            if contact is None:
                contact = await ContactManager.create(
                    input_data={
                        "first_name": lead.first_name,
                        "last_name": lead.last_name,
                        "email": lead.email,
                        "phone": lead.phone,
                        "position": None,
                        "company_id": company_id,
                        "account_id": lead.account_id,
                        "owner_user_id": payload.owner_user_id or user.id,
                    },
                    session=session,
                )
            contact_id = contact.id

        deal_name = payload.name or f"{lead.first_name or ''} {lead.last_name or ''}".strip() or lead.company_name or "Сделка"
        deal_data = {
            "name": deal_name,
            "amount": None,
            "currency": None,
            "expected_close_date": payload.expected_close_date,
            "account_id": lead.account_id,
            "company_id": company_id,
            "contact_id": contact_id,
            "pipeline_id": payload.pipeline_id,
            "stage_id": payload.stage_id,
            "owner_user_id": payload.owner_user_id or user.id,
            "order_index": 0,
        }
        deal = await DealManager.create(input_data=deal_data, session=session)

        # Mark lead as converted
        await LeadManager.update(
            session=session,
            pk=lead_id,
            input_data={
                "status": "converted",
                "converted_deal_id": deal.id,
            },
        )

        await HistoryService.log(
            session=session,
            entity_type="leads",
            entity_id=lead_id,
            action="convert",
            account_id=lead.account_id,
            user_id=user.id,
            changes=[{"field": "converted_deal_id", "old": None, "new": deal.id}],
            meta={"deal_id": deal.id, "pipeline_id": payload.pipeline_id, "stage_id": payload.stage_id},
        )

    return LeadConvertResponse(
        lead_id=lead_id,
        deal_id=deal.id,
        deal=deal,
    )


