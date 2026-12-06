"""Notificacoes do sino (portal e app).

Responsabilidades:
- criar notificacoes (`notify`), com deduplicacao opcional por `reference_id`;
- consultar contagens/lista e marcar como lidas;
- gerar as notificacoes de "jogo da lista de desejos lancado" sob demanda,
  quando o jogador abre o site ou o app (`sync_wishlist_releases`).
"""

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Game, GameStatus, Notification, NotificationType, UserGame

# Quantidade de notificacoes mantidas em destaque no sino.
FEED_LIMIT = 30
WISHLIST_RELEASE_WINDOW_DAYS = 7


def notify(
    db: Session,
    user_id: int,
    *,
    kind: NotificationType,
    title: str,
    body: str,
    url: str | None = None,
    reference_id: int | None = None,
    dedupe: bool = False,
) -> Notification | None:
    """Cria uma notificacao para `user_id`.

    Com `dedupe=True` e `reference_id` informado, nao cria se ja existir uma
    notificacao do mesmo tipo referenciando o mesmo objeto (ex.: mesmo jogo).
    Retorna a notificacao criada ou `None` quando foi ignorada.
    """
    if dedupe and reference_id is not None:
        exists = db.scalar(
            select(Notification.id).where(
                Notification.user_id == user_id,
                Notification.type == kind,
                Notification.reference_id == reference_id,
            )
        )
        if exists is not None:
            return None

    item = Notification(
        user_id=user_id,
        type=kind,
        title=title,
        body=body,
        url=url,
        reference_id=reference_id,
    )
    db.add(item)
    return item


def unread_count(db: Session, user_id: int) -> int:
    """Quantidade de notificacoes nao lidas (alimenta o badge do sino)."""
    total = db.scalar(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user_id, Notification.read_at.is_(None))
    )
    return int(total or 0)


def latest(db: Session, user_id: int, *, limit: int = FEED_LIMIT) -> list[Notification]:
    """Notificacoes mais recentes, nao lidas primeiro."""
    return list(
        db.scalars(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.read_at.is_not(None), Notification.created_at.desc())
            .limit(limit)
        ).all()
    )


def mark_read(db: Session, user_id: int, notification_id: int) -> bool:
    """Marca uma notificacao como lida. Retorna False se nao for do jogador."""
    item = db.get(Notification, notification_id)
    if item is None or item.user_id != user_id:
        return False
    if item.read_at is None:
        item.read_at = datetime.now(timezone.utc)
        db.commit()
    return True


def mark_all_read(db: Session, user_id: int) -> None:
    now = datetime.now(timezone.utc)
    for item in db.scalars(
        select(Notification).where(
            Notification.user_id == user_id, Notification.read_at.is_(None)
        )
    ).all():
        item.read_at = now
    db.commit()


def sync_wishlist_releases(db: Session, user_id: int, *, reference: date | None = None) -> int:
    """Gera notificacoes para jogos da wishlist lancados nos ultimos sete dias.

    A janela inclui hoje e os seis dias anteriores. Cada jogo gera no maximo
    uma notificacao "jogo lancado". Retorna quantas foram criadas.
    """
    today = reference or date.today()
    window_start = today - timedelta(days=WISHLIST_RELEASE_WINDOW_DAYS - 1)
    rows = db.execute(
        select(Game.id, Game.title)
        .join(UserGame, UserGame.game_id == Game.id)
        .where(
            UserGame.user_id == user_id,
            UserGame.status == GameStatus.WANT_TO_PLAY,
            Game.release_date.is_not(None),
            Game.release_date >= window_start,
            Game.release_date <= today,
        )
    ).all()

    created = 0
    for game_id, title in rows:
        item = notify(
            db,
            user_id,
            kind=NotificationType.WISHLIST_RELEASED,
            title="Jogo da sua lista saiu",
            body=f"{title} foi lançado! Que tal começar agora?",
            url="/minha-biblioteca",
            reference_id=game_id,
            dedupe=True,
        )
        if item is not None:
            created += 1

    if created:
        db.commit()
    return created
