"""Endpoints de cadastro, login e perfil do usuario.

Autorizacao: cada usuario so acessa os proprios dados.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core import usernames
from app.core.config import settings
from app.core.password_reset import (
    build_password_reset_path,
    prepare_password_reset,
    reset_password,
    send_password_reset_email,
)
from app.core.security import create_access_token, hash_password, verify_password
from app.core.uploads import remove_support_attachment
from app.models import User
from app.schemas import (
    PasswordChange,
    PasswordResetConfirm,
    PasswordResetRequest,
    PasswordResetRequestResult,
    TokenWithUser,
    UserCreate,
    UserLogin,
    UserRead,
    UsernameAvailability,
    UsernameSet,
)

router = APIRouter(prefix="/auth", tags=["Autenticação"])


def _build_token(user: User) -> TokenWithUser:
    return TokenWithUser(
        access_token=create_access_token(user.id),
        user=UserRead.model_validate(user),
    )


def _authenticate(db: DbSession, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    # Mensagem generica: nao revelar se o e-mail existe.
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha inválidos.")
    return user


@router.post(
    "/register",
    response_model=TokenWithUser,
    status_code=status.HTTP_201_CREATED,
    summary="Cria uma conta e devolve o token de acesso",
)
def register(payload: UserCreate, db: DbSession) -> TokenWithUser:
    email = payload.email.strip().lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Este e-mail já está cadastrado.")
    if usernames.is_taken(db, payload.username):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Este username já está em uso. Escolha outro."
        )

    user = User(
        name=payload.name.strip(),
        username=payload.username,
        email=email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _build_token(user)


@router.get(
    "/username/available",
    response_model=UsernameAvailability,
    summary="Verifica se um username pode ser usado",
)
def username_available(username: str, db: DbSession) -> UsernameAvailability:
    """Feedback em tempo real para o cadastro e a tela de escolher username."""
    try:
        cleaned = usernames.validate_format(username)
    except usernames.UsernameError as problem:
        return UsernameAvailability(
            username=username.strip(), available=False, message=problem.message
        )
    if usernames.is_taken(db, cleaned):
        return UsernameAvailability(
            username=cleaned,
            available=False,
            message="Este username já está em uso. Escolha outro.",
        )
    return UsernameAvailability(username=cleaned, available=True)


@router.post(
    "/username",
    response_model=UserRead,
    summary="Define o username do usuário autenticado",
)
def set_username(payload: UsernameSet, current_user: CurrentUser, db: DbSession) -> User:
    """Usado pelas contas antigas (sem username) e para trocar o username depois."""
    try:
        username = usernames.validate_available(
            db, payload.username, exclude_user_id=current_user.id
        )
    except usernames.UsernameError as problem:
        raise HTTPException(problem.status_code, problem.message) from problem

    current_user.username = username
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/login", response_model=TokenWithUser, summary="Login com e-mail e senha (JSON)")
def login(payload: UserLogin, db: DbSession) -> TokenWithUser:
    return _build_token(_authenticate(db, payload.email, payload.password))


@router.post(
    "/token",
    response_model=TokenWithUser,
    summary="Login no formato OAuth2 (usado pelo botão Authorize da documentação)",
)
def login_oauth2(db: DbSession, form: OAuth2PasswordRequestForm = Depends()) -> TokenWithUser:
    return _build_token(_authenticate(db, form.username, form.password))


@router.get("/me", response_model=UserRead, summary="Perfil do usuário autenticado")
def me(current_user: CurrentUser) -> User:
    return current_user


@router.post(
    "/onboarding",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Marcar o onboarding como concluído na conta",
)
def complete_onboarding(current_user: CurrentUser, db: DbSession) -> Response:
    """Registra na conta que o tutorial foi visto.

    Fica no servidor para o onboarding nao reaparecer em outro dispositivo
    (web/app) nem a cada nova instalacao do app. Idempotente: manter a data
    original quando ja foi concluido antes deixa o historico coerente.
    """
    if current_user.onboarding_seen_at is None:
        current_user.onboarding_seen_at = datetime.now(timezone.utc)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Troca a senha do usuário autenticado",
)
def change_password(payload: PasswordChange, current_user: CurrentUser, db: DbSession) -> Response:
    """Exige a senha atual: o token sozinho nao pode trocar a senha da conta."""
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A senha atual não confere.")
    if payload.new_password == payload.current_password:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "A nova senha precisa ser diferente da atual.",
        )

    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/password/forgot",
    response_model=PasswordResetRequestResult,
    summary="Solicita um link para redefinir a senha",
)
def forgot_password(
    payload: PasswordResetRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
) -> PasswordResetRequestResult:
    delivery = prepare_password_reset(db, str(payload.email))
    reset_path: str | None = None
    if delivery is not None:
        background_tasks.add_task(send_password_reset_email, *delivery)
        # Atalho de desenvolvimento (PASSWORD_RESET_SHOW_LINK): devolve tambem o
        # link para o app exibir na tela, sem depender de e-mail. Em producao
        # fica desligado e a resposta continua generica (anti-enumeracao).
        if settings.password_reset_show_link:
            reset_path = build_password_reset_path(delivery[1])
    return PasswordResetRequestResult(
        message=(
            "Se o e-mail estiver cadastrado, enviaremos um link para redefinir a senha."
        ),
        reset_path=reset_path,
    )


@router.post(
    "/password/reset",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Redefine a senha usando um link temporário",
)
def reset_forgotten_password(payload: PasswordResetConfirm, db: DbSession) -> Response:
    if not reset_password(db, payload.token, payload.new_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Este link é inválido ou expirou. Solicite um novo.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Exclui permanentemente a conta autenticada",
)
def delete_account(current_user: CurrentUser, db: DbSession) -> Response:
    """Remove os dados pessoais e encerra as sessoes ao invalidar o usuario."""
    attachments = [
        request.attachment_url
        for request in current_user.support_requests
        if request.attachment_url
    ]
    db.delete(current_user)
    db.commit()
    for attachment_url in attachments:
        remove_support_attachment(attachment_url)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/config", summary="Configurações públicas consumidas pelo app mobile")
def app_config() -> dict[str, object]:
    return {
        "score_min": 0,
        "score_max": 10,
        "token_expire_minutes": settings.access_token_expire_minutes,
    }
