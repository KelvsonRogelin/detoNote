"""Criacao, envio e consumo de links de redefinicao de senha."""

import hashlib
import logging
import secrets
import smtplib
import ssl
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from urllib.parse import urlencode

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.models import PasswordResetToken, User

logger = logging.getLogger(__name__)


def prepare_password_reset(db: Session, email: str) -> tuple[str, str] | None:
    """Cria um link temporario sem revelar se o e-mail esta cadastrado."""
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None:
        return None

    now = datetime.now(UTC)
    resend_after = now - timedelta(seconds=settings.password_reset_resend_seconds)
    recent_token = db.scalar(
        select(PasswordResetToken.id).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.created_at >= resend_after,
        )
    )
    if recent_token is not None:
        return None

    db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    raw_token = secrets.token_urlsafe(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=_hash_token(raw_token),
            expires_at=now + timedelta(minutes=settings.password_reset_token_expire_minutes),
        )
    )
    db.commit()
    return user.email, raw_token


def is_password_reset_token_valid(db: Session, raw_token: str) -> bool:
    if not raw_token:
        return False
    return (
        db.scalar(
            select(PasswordResetToken.id).where(
                PasswordResetToken.token_hash == _hash_token(raw_token),
                PasswordResetToken.expires_at > datetime.now(UTC),
            )
        )
        is not None
    )


def reset_password(db: Session, raw_token: str, new_password: str) -> bool:
    """Troca a senha e consome todos os links pendentes da conta."""
    if not raw_token:
        return False

    reset_token = db.scalar(
        select(PasswordResetToken)
        .where(
            PasswordResetToken.token_hash == _hash_token(raw_token),
            PasswordResetToken.expires_at > datetime.now(UTC),
        )
        .with_for_update()
    )
    if reset_token is None:
        return False

    user = db.get(User, reset_token.user_id)
    if user is None:
        db.delete(reset_token)
        db.commit()
        return False

    user.password_hash = hash_password(new_password)
    db.execute(
        delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id)
    )
    db.commit()
    return True


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def build_password_reset_path(raw_token: str) -> str:
    """Caminho relativo do portal que consome o token.

    Relativo para funcionar tanto no portal (mesma origem) quanto no app,
    que monta a URL completa a partir do proprio endereco da API.
    """
    query = urlencode({"token": raw_token})
    return f"/redefinir-senha?{query}"


def send_password_reset_email(email: str, raw_token: str) -> None:
    reset_url = f"{settings.public_web_url.rstrip('/')}{build_password_reset_path(raw_token)}"

    if not settings.smtp_host or not settings.smtp_from_email:
        if settings.password_reset_show_link:
            logger.info("Link local de redefinicao de senha: %s", reset_url)
        else:
            logger.error("SMTP nao configurado; e-mail de redefinicao nao enviado.")
        return

    message = EmailMessage()
    message["Subject"] = "Redefina sua senha do DetoNOTE"
    message["From"] = settings.smtp_from_email
    message["To"] = email
    message.set_content(
        "Recebemos uma solicitacao para redefinir sua senha do DetoNOTE.\n\n"
        f"Acesse este link em ate {settings.password_reset_token_expire_minutes} minutos:\n"
        f"{reset_url}\n\n"
        "Se voce nao solicitou a redefinicao, ignore este e-mail."
    )

    try:
        if settings.smtp_use_ssl:
            with smtplib.SMTP_SSL(
                settings.smtp_host,
                settings.smtp_port,
                timeout=10,
                context=ssl.create_default_context(),
            ) as smtp:
                _send_message(smtp, message)
        else:
            with smtplib.SMTP(
                settings.smtp_host, settings.smtp_port, timeout=10
            ) as smtp:
                if settings.smtp_starttls:
                    smtp.starttls(context=ssl.create_default_context())
                _send_message(smtp, message)
    except (OSError, smtplib.SMTPException):
        logger.error("Falha ao enviar e-mail de redefinicao de senha.")


def _send_message(smtp: smtplib.SMTP, message: EmailMessage) -> None:
    if settings.smtp_username:
        smtp.login(settings.smtp_username, settings.smtp_password or "")
    smtp.send_message(message)
