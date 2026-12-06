"""Compartilhamento de desafios entre amigos.

O desafio continua pertencendo a quem o criou. Compartilhar cria um convite
(`ChallengeShare`) para um amigo; o amigo aceita (passa a participar, com o
proprio progresso) ou recusa. Todos os eventos geram notificacoes no sino.

Regras:
- so o dono convida, e apenas para amigos confirmados;
- um convite por amigo em cada desafio (recusar permite reconvidar);
- aceitar torna o amigo participante; ele pode sair quando quiser.
"""

from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.friends import are_friends
from app.core.notifications import notify
from app.models import (
    Challenge,
    ChallengeShare,
    ChallengeShareStatus,
    NotificationType,
    User,
)


class ChallengeShareError(Exception):
    """Erro de regra de compartilhamento (mensagem exibida ao jogador)."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def share_for(db: Session, challenge_id: int, user_id: int) -> ChallengeShare | None:
    """Convite/participacao de um usuario em um desafio, se existir."""
    return db.scalar(
        select(ChallengeShare).where(
            ChallengeShare.challenge_id == challenge_id,
            ChallengeShare.user_id == user_id,
        )
    )


def visible_challenges(db: Session, user_id: int) -> list[Challenge]:
    """Desafios visiveis ao jogador: os que ele criou e os que aceitou."""
    shared_ids = select(ChallengeShare.challenge_id).where(
        ChallengeShare.user_id == user_id,
        ChallengeShare.status == ChallengeShareStatus.ACCEPTED,
    )
    return list(
        db.scalars(
            select(Challenge)
            .where(or_(Challenge.user_id == user_id, Challenge.id.in_(shared_ids)))
            .order_by(Challenge.created_at.desc(), Challenge.id.desc())
        ).all()
    )


def pending_invites(db: Session, user_id: int) -> list[ChallengeShare]:
    """Convites que aguardam a resposta do jogador."""
    return list(
        db.scalars(
            select(ChallengeShare)
            .where(
                ChallengeShare.user_id == user_id,
                ChallengeShare.status == ChallengeShareStatus.PENDING,
            )
            .order_by(ChallengeShare.created_at.desc(), ChallengeShare.id.desc())
        ).all()
    )


def share_challenge(
    db: Session, owner: User, challenge: Challenge, username: str
) -> ChallengeShare:
    """Convida um amigo (pelo username) para participar do desafio."""
    if challenge.user_id != owner.id:
        raise ChallengeShareError("Este desafio não é seu.", status_code=403)

    target = db.scalar(
        select(User).where(func.lower(User.username) == username.strip().lower())
    )
    if target is None:
        raise ChallengeShareError(
            "Não encontramos nenhum jogador com esse username.", status_code=404
        )
    if target.id == owner.id:
        raise ChallengeShareError("Você não pode convidar você mesmo.")
    if not are_friends(db, owner.id, target.id):
        raise ChallengeShareError("Você só pode convidar amigos para o desafio.")

    existing = share_for(db, challenge.id, target.id)
    if existing is not None:
        if existing.status is ChallengeShareStatus.ACCEPTED:
            raise ChallengeShareError("Este amigo já está participando do desafio.", status_code=409)
        if existing.status is ChallengeShareStatus.PENDING:
            raise ChallengeShareError("Você já convidou este amigo.", status_code=409)
        # Convite recusado antes: reaproveita o registro com um novo pedido.
        existing.status = ChallengeShareStatus.PENDING
        existing.responded_at = None
        item = existing
    else:
        item = ChallengeShare(
            challenge_id=challenge.id,
            user_id=target.id,
            status=ChallengeShareStatus.PENDING,
        )
        db.add(item)

    db.flush()
    notify(
        db,
        target.id,
        kind=NotificationType.CHALLENGE_INVITE,
        title="Convite de desafio",
        body=f"{owner.username or owner.name} te convidou para o desafio “{challenge.title}”.",
        url="/desafios",
        reference_id=item.id,
    )
    db.commit()
    db.refresh(item)
    return item


def respond_to_share(db: Session, share: ChallengeShare, *, accept: bool) -> ChallengeShare:
    """Aceita ou recusa um convite pendente, avisando o dono quando aceito."""
    if share.status is not ChallengeShareStatus.PENDING:
        raise ChallengeShareError("Este convite já foi respondido.", status_code=409)

    share.status = (
        ChallengeShareStatus.ACCEPTED if accept else ChallengeShareStatus.DECLINED
    )
    share.responded_at = datetime.now(timezone.utc)

    if accept:
        notify(
            db,
            share.challenge.user_id,
            kind=NotificationType.CHALLENGE_ACCEPTED,
            title="Desafio aceito",
            body=(
                f"{share.user.username or share.user.name} aceitou o desafio "
                f"“{share.challenge.title}”."
            ),
            url="/desafios",
            reference_id=share.id,
        )
    db.commit()
    db.refresh(share)
    return share


def leave_challenge(db: Session, user_id: int, challenge_id: int) -> None:
    """Sai de um desafio compartilhado que o jogador havia aceitado."""
    share = share_for(db, challenge_id, user_id)
    if share is None or share.status is not ChallengeShareStatus.ACCEPTED:
        raise ChallengeShareError("Você não participa deste desafio.", status_code=404)
    db.delete(share)
    db.commit()
