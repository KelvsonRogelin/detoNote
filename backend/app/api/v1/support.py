"""Suporte do usuario autenticado: relatar bug, pedir jogo ou tirar duvidas.

Regras de negocio:
- cada usuario so enxerga os proprios chamados;
- todo chamado nasce com status ``OPEN`` (a triagem e feita no backoffice);
- o anexo de imagem e opcional e fica em ``/static/img/support``.
"""

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status as http_status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.uploads import save_support_attachment
from app.models import SupportRequest, SupportRequestStatus, SupportRequestType
from app.schemas import SupportRequestRead

router = APIRouter(prefix="/support", tags=["Suporte"])


@router.get("", response_model=list[SupportRequestRead], summary="Lista os chamados do usuário")
def list_requests(
    current_user: CurrentUser,
    db: DbSession,
    status: SupportRequestStatus | None = None,
) -> list[SupportRequest]:
    stmt = select(SupportRequest).where(SupportRequest.user_id == current_user.id)
    if status is not None:
        stmt = stmt.where(SupportRequest.status == status)
    stmt = stmt.order_by(SupportRequest.created_at.desc(), SupportRequest.id.desc())
    return list(db.scalars(stmt).all())


@router.post(
    "",
    response_model=SupportRequestRead,
    status_code=http_status.HTTP_201_CREATED,
    summary="Abre um chamado de suporte",
)
def create_request(
    current_user: CurrentUser,
    db: DbSession,
    type: SupportRequestType = Form(...),
    subject: str = Form(..., min_length=3, max_length=160),
    message: str = Form(..., min_length=10, max_length=4000),
    attachment: UploadFile | None = File(None),
) -> SupportRequest:
    try:
        attachment_url = save_support_attachment(attachment)
    except ValueError as error:
        raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail=str(error)) from error

    request = SupportRequest(
        user_id=current_user.id,
        type=type,
        subject=subject.strip(),
        message=message.strip(),
        attachment_url=attachment_url,
        status=SupportRequestStatus.OPEN,
    )
    db.add(request)
    db.commit()
    db.refresh(request)
    return request
