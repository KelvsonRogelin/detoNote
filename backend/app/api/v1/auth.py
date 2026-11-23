"""Endpoints de cadastro, login e perfil do usuario.

Autorizacao: cada usuario so acessa os proprios dados.
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas import PasswordChange, TokenWithUser, UserCreate, UserLogin, UserRead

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

    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _build_token(user)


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


@router.get("/config", summary="Configurações públicas consumidas pelo app mobile")
def app_config() -> dict[str, object]:
    return {
        "score_min": 0,
        "score_max": 10,
        "token_expire_minutes": settings.access_token_expire_minutes,
    }
