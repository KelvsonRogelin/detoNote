"""Portal web (Jinja2 + HTMX): landing, catalogo, detonados, conta e biblioteca.

Fase Web (W1-W5):
- W1: base do portal, landing e download;
- W2: catalogo publico de jogos;
- W3: detonados publicos;
- W4: conta do jogador (cadastro, login, perfil);
- W5: Minha Biblioteca (paridade com o app mobile).

O portal compartilha o mesmo backend e o mesmo banco da API usada pelo app
mobile, entao a conta e os dados (biblioteca, detonados) sao os mesmos.
"""

import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import BASE_DIR, settings
from app.core.security import hash_password, verify_password
from app.db.session import get_db
from app.models import (
    PRIORITY_ORDER,
    Game,
    GamePlatform,
    GameStatus,
    Guide,
    GuideStatus,
    Platform,
    Priority,
    User,
    UserGame,
)
from app.schemas import UserCreate
from app.web.deps import CurrentPlayer, OptionalPlayer
from app.web.session import create_player_cookie

TEMPLATES_DIR = Path(BASE_DIR) / "app" / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(include_in_schema=False)

# Itens de navegacao publicos do portal.
WEB_NAV: tuple[tuple[str, str], ...] = (
    ("Início", "/"),
    ("Jogos", "/jogos"),
    ("Detonados", "/guias"),
    ("Baixar o app", "/baixar"),
)

# Navegacao exibida apenas para o jogador logado.
PLAYER_NAV: tuple[tuple[str, str], ...] = (("Minha Biblioteca", "/minha-biblioteca"),)

# Limite de itens exibidos nas listagens publicas (catalogo pequeno por ora).
LIST_LIMIT = 60

LOGIN_URL = "/entrar"
REGISTER_URL = "/criar-conta"
LIBRARY_URL = "/minha-biblioteca"
PLAYER_COOKIE_MAX_AGE = 60 * 60 * 24 * 30  # 30 dias

STEPS = (
    ("1. Baixe o APK", "Toque em \"Baixar o app\" no seu celular Android (ou leia o QR Code)."),
    ("2. Permita a instalação", "Autorize instalar apps de fontes desconhecidas quando o Android pedir."),
    ("3. Entre com sua conta", "Use o mesmo e-mail e senha do portal — sua biblioteca aparece igual."),
)


def _initials(name: str) -> str:
    """Iniciais do jogador para o avatar (ex.: 'Ana Jogadora' -> 'AJ')."""
    parts = [part for part in (name or "").split() if part]
    if not parts:
        return "?"
    first, last = parts[0][0], parts[-1][0]
    return (first + (last if len(parts) > 1 else "")).upper()


# Disponivel nos templates (ex.: avatar do header).
templates.env.globals["initials"] = _initials

_CURRENCY_SYMBOLS = {"BRL": "R$", "USD": "US$", "EUR": "€"}


def _format_price(cents: int | None, currency: str = "BRL") -> str:
    """Formata um preco em centavos (ex.: 19990 -> 'R$ 199,90')."""
    if cents is None:
        return ""
    text = f"{cents / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    symbol = _CURRENCY_SYMBOLS.get(currency, currency)
    return f"{symbol} {text}"


# Disponivel nos templates (ex.: preco das ofertas).
templates.env.globals["format_price"] = _format_price


# Progresso em marcos ancorados (modelo A'): 5 estagios nomeados.
# O banco continua guardando um inteiro 0-100; aqui apenas ancoramos o valor no
# marco mais proximo para desenhar a trilha e o rotulo. A platina e marco
# separado (nao entra no progresso).
PROGRESS_MILESTONES: tuple[tuple[int, str], ...] = (
    (0, "Não iniciado"),
    (25, "Comecei"),
    (50, "Metade"),
    (75, "Quase lá"),
    (100, "Zerado"),
)


def _progress_milestone(progress: int | None) -> int:
    """Ancora um progresso 0-100 no marco mais proximo (0/25/50/75/100)."""
    value = progress or 0
    if value <= 0:
        return 0
    if value >= 100:
        return 100
    return min(75, max(25, int(round(value / 25.0)) * 25))


def _progress_segments(progress: int | None) -> int:
    """Numero de segmentos acesos na trilha (0-4) para um progresso 0-100."""
    return _progress_milestone(progress) // 25


def _progress_label(progress: int | None) -> str:
    """Rotulo do marco alcancado (ex.: 'Metade')."""
    milestone = _progress_milestone(progress)
    for value, label in PROGRESS_MILESTONES:
        if value == milestone:
            return label
    return PROGRESS_MILESTONES[0][1]


# Filtros/global usados nos templates de biblioteca.
templates.env.filters["progress_milestone"] = _progress_milestone
templates.env.filters["progress_segments"] = _progress_segments
templates.env.filters["progress_label"] = _progress_label
templates.env.globals["progress_milestones"] = PROGRESS_MILESTONES


def _context(
    request: Request,
    *,
    active: str,
    player: User | None = None,
    **extra: object,
) -> dict:
    context: dict = {
        "nav": WEB_NAV,
        "player_nav": PLAYER_NAV,
        "active": active,
        "player": player,
        "app_download_url": settings.app_download_url,
    }
    context.update(extra)
    return context


def _absolute_url(request: Request, url: str) -> str:
    if url.startswith("/"):
        return f"{str(request.base_url).rstrip('/')}{url}"
    return url


def _is_htmx(request: Request) -> bool:
    """Diferencia navegacao normal de requisicao parcial (HTMX)."""
    return request.headers.get("hx-request") == "true"


def _safe_next(value: str | None, default: str = LIBRARY_URL) -> str:
    """Evita redirecionamento aberto: aceita apenas caminhos internos."""
    if value and value.startswith("/") and not value.startswith("//"):
        return value
    return default


def _not_found(request: Request, player: User | None = None) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "web/not_found.html",
        _context(request, active="", player=player),
        status_code=404,
    )


def _set_player_cookie(response: RedirectResponse, user_id: int) -> None:
    response.set_cookie(
        key=settings.player_session_cookie_name,
        value=create_player_cookie(user_id),
        httponly=True,
        samesite="lax",
        secure=not settings.debug,
        max_age=PLAYER_COOKIE_MAX_AGE,
    )


def _published_guides(db: Session, *, game_id: int | None = None, term: str = "") -> list[Guide]:
    stmt = select(Guide).join(Game).where(Guide.status == GuideStatus.PUBLISHED)
    if game_id is not None:
        stmt = stmt.where(Guide.game_id == game_id)
    if term:
        like = f"%{term.lower()}%"
        stmt = stmt.where(
            or_(func.lower(Guide.title).like(like), func.lower(Game.title).like(like))
        )
    stmt = stmt.order_by(Guide.updated_at.desc(), Guide.id.desc()).limit(LIST_LIMIT)
    return list(db.scalars(stmt).all())


def _qr_svg(data: str) -> str:
    """Gera um QR Code como SVG inline (responsivo, sem Pillow)."""
    qr = qrcode.QRCode(image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    svg = qr.make_image().to_string(encoding="unicode")
    svg = svg[svg.index("<svg") :]
    # Remove o tamanho fixo para o SVG ocupar o container (100% x 100%).
    svg = re.sub(r'\s(?:width|height)="[^"]*"', "", svg, count=2)
    return svg.replace("<svg", '<svg class="h-full w-full"', 1)


@router.get("/", response_class=HTMLResponse)
def landing(
    request: Request, player: OptionalPlayer, db: Session = Depends(get_db)
) -> HTMLResponse:
    if player is not None:
        status_counts = dict(
            db.execute(
                select(UserGame.status, func.count(UserGame.id))
                .where(UserGame.user_id == player.id)
                .group_by(UserGame.status)
            ).all()
        )
        active_entries = list(
            db.scalars(
                select(UserGame)
                .where(
                    UserGame.user_id == player.id,
                    UserGame.status.in_((GameStatus.PLAYING, GameStatus.PAUSED)),
                )
                .order_by(UserGame.updated_at.desc(), UserGame.id.desc())
                .limit(4)
            ).all()
        )
        wishlist_entries = list(
            db.scalars(
                select(UserGame)
                .where(
                    UserGame.user_id == player.id,
                    UserGame.status == GameStatus.WANT_TO_PLAY,
                )
                .order_by(PRIORITY_ORDER, UserGame.updated_at.desc(), UserGame.id.desc())
                .limit(4)
            ).all()
        )
        recommended_guides = list(
            db.scalars(
                select(Guide)
                .where(
                    Guide.status == GuideStatus.PUBLISHED,
                    Guide.game_id.in_(
                        select(UserGame.game_id).where(UserGame.user_id == player.id)
                    ),
                )
                .order_by(Guide.updated_at.desc(), Guide.id.desc())
                .limit(4)
            ).all()
        )
        counts = {
            "total": sum(status_counts.values()),
            "playing": status_counts.get(GameStatus.PLAYING, 0),
            "paused": status_counts.get(GameStatus.PAUSED, 0),
            "wishlist": status_counts.get(GameStatus.WANT_TO_PLAY, 0),
            "completed": status_counts.get(GameStatus.COMPLETED, 0),
        }
        return templates.TemplateResponse(
            request,
            "web/player_home.html",
            _context(
                request,
                active="/",
                player=player,
                counts=counts,
                active_entries=active_entries,
                wishlist_entries=wishlist_entries,
                recommended_guides=recommended_guides,
            ),
        )

    featured = db.scalars(
        select(Game).order_by(Game.created_at.desc(), Game.id.desc()).limit(6)
    ).all()
    stats = {
        "games": db.scalar(select(func.count()).select_from(Game)) or 0,
        "platforms": db.scalar(select(func.count()).select_from(Platform)) or 0,
        "guides": db.scalar(
            select(func.count()).select_from(Guide).where(Guide.status == GuideStatus.PUBLISHED)
        )
        or 0,
    }
    return templates.TemplateResponse(
        request,
        "web/landing.html",
        _context(request, active="/", player=player, featured=featured, stats=stats),
    )


@router.get("/baixar", response_class=HTMLResponse)
def download(request: Request, player: OptionalPlayer) -> HTMLResponse:
    absolute_url = _absolute_url(request, settings.app_download_url)
    return templates.TemplateResponse(
        request,
        "web/download.html",
        _context(
            request,
            active="/baixar",
            player=player,
            download_url=settings.app_download_url,
            absolute_url=absolute_url,
            qr_svg=_qr_svg(absolute_url),
            steps=STEPS,
        ),
    )


# ---------------------------------------------------------------------------
# Catalogo publico (W2): lista com busca/filtros e detalhe do jogo
# ---------------------------------------------------------------------------


def _catalog_filters(db: Session) -> dict:
    genres = [
        genre
        for genre in db.scalars(
            select(Game.genre).where(Game.genre.is_not(None)).distinct().order_by(Game.genre)
        ).all()
        if genre
    ]
    return {
        "platforms": list(db.scalars(select(Platform).order_by(Platform.name)).all()),
        "genres": genres,
    }


@router.get("/jogos", response_class=HTMLResponse)
def games_catalog(
    request: Request,
    player: OptionalPlayer,
    q: str = "",
    platform_id: str = "",
    genre: str = "",
    new_releases: bool = False,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    term = q.strip()
    genre_term = genre.strip()
    # O select envia string vazia quando nada esta escolhido.
    platform_value = int(platform_id) if platform_id.strip().isdigit() else None

    stmt = select(Game)
    if term:
        stmt = stmt.where(func.lower(Game.title).like(f"%{term.lower()}%"))
    if genre_term:
        stmt = stmt.where(func.lower(Game.genre) == genre_term.lower())
    if platform_value is not None:
        stmt = stmt.where(Game.platforms.any(GamePlatform.platform_id == platform_value))
    if new_releases:
        stmt = stmt.where(Game.is_new_release.is_(True))
    games = list(db.scalars(stmt.order_by(Game.title).limit(LIST_LIMIT)).all())

    context = _context(
        request,
        active="/jogos",
        player=player,
        games=games,
        q=term,
        selected_platform=platform_value,
        selected_genre=genre_term,
        new_releases_only=new_releases,
        **_catalog_filters(db),
    )
    # HTMX troca apenas a grade de resultados; navegacao normal devolve a pagina.
    template = "web/_game_grid.html" if _is_htmx(request) else "web/games.html"
    return templates.TemplateResponse(request, template, context)


@router.get("/jogos/{slug}", response_class=HTMLResponse)
def game_detail(
    slug: str, request: Request, player: OptionalPlayer, db: Session = Depends(get_db)
) -> HTMLResponse:
    game = db.scalar(select(Game).where(Game.slug == slug))
    if game is None:
        return _not_found(request, player)
    guides = _published_guides(db, game_id=game.id)

    library_entry = None
    if player is not None:
        library_entry = db.scalar(
            select(UserGame).where(UserGame.user_id == player.id, UserGame.game_id == game.id)
        )

    # Ofertas visiveis, da mais barata para a mais cara (preco ausente por ultimo).
    offers = sorted(
        game.active_offers,
        key=lambda offer: (offer.price_cents is None, offer.price_cents or 0, offer.store.lower()),
    )
    best_offer_id = next((offer.id for offer in offers if offer.price_cents is not None), None)

    return templates.TemplateResponse(
        request,
        "web/game_detail.html",
        _context(
            request,
            active="/jogos",
            player=player,
            game=game,
            guides=guides,
            library_entry=library_entry,
            offers=offers,
            best_offer_id=best_offer_id,
        ),
    )


# ---------------------------------------------------------------------------
# Detonados publicos (W3): lista e leitura por secoes
# ---------------------------------------------------------------------------


@router.get("/guias", response_class=HTMLResponse)
def guides_catalog(
    request: Request,
    player: OptionalPlayer,
    q: str = "",
    db: Session = Depends(get_db),
) -> HTMLResponse:
    term = q.strip()
    guides = _published_guides(db, term=term)
    return templates.TemplateResponse(
        request,
        "web/guides.html",
        _context(request, active="/guias", player=player, guides=guides, q=term),
    )


@router.get("/guias/{slug}", response_class=HTMLResponse)
def guide_detail(
    slug: str, request: Request, player: OptionalPlayer, db: Session = Depends(get_db)
) -> HTMLResponse:
    guide = db.scalar(
        select(Guide).where(Guide.slug == slug, Guide.status == GuideStatus.PUBLISHED)
    )
    if guide is None:
        return _not_found(request, player)
    return templates.TemplateResponse(
        request,
        "web/guide_detail.html",
        _context(request, active="/guias", player=player, guide=guide, sections=guide.sections),
    )


# ---------------------------------------------------------------------------
# Conta do jogador (W4): cadastro, login, perfil
# ---------------------------------------------------------------------------


@router.get("/entrar", response_class=HTMLResponse)
def login_form(request: Request, player: OptionalPlayer, next: str = "") -> HTMLResponse:
    if player is not None:
        return RedirectResponse(url=LIBRARY_URL, status_code=303)
    return templates.TemplateResponse(
        request,
        "web/login.html",
        _context(request, active="/entrar", next=_safe_next(next, "/") if next else ""),
    )


@router.post("/entrar", response_class=HTMLResponse)
def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    next: str = Form(""),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))

    if user is None or not verify_password(password, user.password_hash):
        return templates.TemplateResponse(
            request,
            "web/login.html",
            _context(
                request,
                active="/entrar",
                error="E-mail ou senha inválidos.",
                email=email,
                next=_safe_next(next, "/") if next else "",
            ),
            status_code=401,
        )

    response = RedirectResponse(url=_safe_next(next), status_code=303)
    _set_player_cookie(response, user.id)
    return response


@router.get("/criar-conta", response_class=HTMLResponse)
def register_form(request: Request, player: OptionalPlayer, next: str = "") -> HTMLResponse:
    if player is not None:
        return RedirectResponse(url=LIBRARY_URL, status_code=303)
    return templates.TemplateResponse(
        request,
        "web/register.html",
        _context(request, active="/criar-conta", next=_safe_next(next, "/") if next else ""),
    )


@router.post("/criar-conta", response_class=HTMLResponse)
def register_submit(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    next: str = Form(""),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    email = email.strip().lower()
    form = {"name": name, "email": email, "next": next}

    try:
        data = UserCreate(name=name, email=email, password=password)
    except ValidationError:
        return templates.TemplateResponse(
            request,
            "web/register.html",
            _context(
                request,
                active="/criar-conta",
                error="Confira os dados: nome (2+), e-mail válido e senha com 8+ caracteres.",
                **form,
            ),
            status_code=400,
        )

    if db.scalar(select(User.id).where(User.email == data.email)) is not None:
        return templates.TemplateResponse(
            request,
            "web/register.html",
            _context(
                request,
                active="/criar-conta",
                error="Este e-mail já está cadastrado.",
                **form,
            ),
            status_code=409,
        )

    user = User(name=data.name.strip(), email=data.email, password_hash=hash_password(data.password))
    db.add(user)
    db.commit()
    db.refresh(user)

    response = RedirectResponse(url=_safe_next(next), status_code=303)
    _set_player_cookie(response, user.id)
    return response


@router.post("/sair")
def logout() -> RedirectResponse:
    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie(settings.player_session_cookie_name)
    return response


def _profile_counts(db: Session, player: User) -> dict[str, int]:
    return {
        "library": db.scalar(
            select(func.count()).select_from(UserGame).where(UserGame.user_id == player.id)
        )
        or 0,
    }


@router.get("/perfil", response_class=HTMLResponse)
def profile(request: Request, player: CurrentPlayer, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "web/profile.html",
        _context(request, active="/perfil", player=player, counts=_profile_counts(db, player)),
    )


@router.post("/perfil/senha", response_class=HTMLResponse)
def profile_change_password(
    request: Request,
    player: CurrentPlayer,
    current_password: str = Form(...),
    new_password: str = Form(...),
    confirm_password: str = Form(...),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Troca a senha do jogador logado, exigindo a senha atual."""

    def error(message: str) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "web/profile.html",
            _context(
                request,
                active="/perfil",
                player=player,
                counts=_profile_counts(db, player),
                error=message,
            ),
            status_code=400,
        )

    if not verify_password(current_password, player.password_hash):
        return error("A senha atual não confere.")
    if len(new_password) < 8:
        return error("A nova senha precisa ter ao menos 8 caracteres.")
    if new_password != confirm_password:
        return error("A confirmação não corresponde à nova senha.")
    if new_password == current_password:
        return error("A nova senha precisa ser diferente da atual.")

    player.password_hash = hash_password(new_password)
    db.commit()
    return RedirectResponse(url="/perfil?senha=ok", status_code=303)


# ---------------------------------------------------------------------------
# Minha Biblioteca (W5): paridade com o app mobile
# ---------------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _get_entry(db: Session, user_id: int, game_id: int) -> UserGame | None:
    return db.scalar(
        select(UserGame).where(UserGame.user_id == user_id, UserGame.game_id == game_id)
    )


def _apply_status_dates(entry: UserGame, new_status: GameStatus) -> None:
    """Preenche as datas apenas uma vez, quando o status correspondente aparece."""
    if new_status == GameStatus.PLAYING and entry.started_at is None:
        entry.started_at = _now()
    if new_status == GameStatus.COMPLETED and entry.completed_at is None:
        entry.completed_at = _now()


def _parse_enum(enum_cls, value: str | None):
    """Converte o valor enviado pelo formulario; vazio vira None."""
    if not value:
        return None
    try:
        return enum_cls(value)
    except ValueError:
        return None


@router.get("/minha-biblioteca", response_class=HTMLResponse)
def player_library(
    request: Request,
    player: CurrentPlayer,
    status: str = "",
    priority: str = "",
    platform_id: str = "",
    genre: str = "",
    q: str = "",
    db: Session = Depends(get_db),
) -> HTMLResponse:
    selected_status = _parse_enum(GameStatus, status)
    selected_priority = _parse_enum(Priority, priority)
    selected_platform_id = int(platform_id) if platform_id.strip().isdigit() else None
    selected_genre = genre.strip() or None
    query = q.strip() or None

    stmt = select(UserGame).where(UserGame.user_id == player.id)
    if selected_status is not None:
        stmt = stmt.where(UserGame.status == selected_status)
    if selected_priority is not None:
        stmt = stmt.where(UserGame.priority == selected_priority)
    if selected_platform_id is not None:
        stmt = stmt.where(UserGame.platform_id == selected_platform_id)
    if selected_genre is not None:
        stmt = stmt.where(UserGame.game.has(Game.genre == selected_genre))
    if query is not None:
        stmt = stmt.where(UserGame.game.has(Game.title.ilike(f"%{query}%")))
    # Ordenada por prioridade (Alta -> Baixa; sem prioridade por ultimo).
    entries = list(
        db.scalars(
            stmt.order_by(PRIORITY_ORDER, UserGame.updated_at.desc(), UserGame.id.desc())
        ).all()
    )

    total = db.scalar(
        select(func.count()).select_from(UserGame).where(UserGame.user_id == player.id)
    ) or 0
    wishlist_count = db.scalar(
        select(func.count())
        .select_from(UserGame)
        .where(UserGame.user_id == player.id, UserGame.status == GameStatus.WANT_TO_PLAY)
    ) or 0

    # Opcoes do builder: apenas o que o jogador realmente tem na biblioteca.
    genres = list(
        db.scalars(
            select(Game.genre)
            .join(UserGame, UserGame.game_id == Game.id)
            .where(UserGame.user_id == player.id, Game.genre.is_not(None))
            .distinct()
            .order_by(Game.genre)
        ).all()
    )
    platforms = list(
        db.scalars(
            select(Platform)
            .join(UserGame, UserGame.platform_id == Platform.id)
            .where(UserGame.user_id == player.id)
            .distinct()
            .order_by(Platform.name)
        ).all()
    )

    return templates.TemplateResponse(
        request,
        "web/library.html",
        _context(
            request,
            active="/minha-biblioteca",
            player=player,
            entries=entries,
            total=total,
            wishlist_count=wishlist_count,
            presets=_library_presets(
                selected_status, selected_priority, selected_platform_id, selected_genre, query
            ),
            statuses=list(GameStatus),
            priorities=list(Priority),
            genres=genres,
            platforms=platforms,
            selected_status=selected_status,
            selected_priority=selected_priority,
            selected_platform_id=selected_platform_id,
            selected_genre=selected_genre,
            query=query,
            has_filter=any(
                [
                    selected_status,
                    selected_priority,
                    selected_platform_id,
                    selected_genre,
                    query,
                ]
            ),
        ),
    )


def _library_presets(
    selected_status: GameStatus | None,
    selected_priority: Priority | None,
    selected_platform_id: int | None,
    selected_genre: str | None,
    query: str | None,
) -> list[dict]:
    """Filtros pre-definidos (atalhos) da biblioteca, com o ativo marcado."""
    definitions: list[tuple[str, dict[str, str]]] = [
        ("Todos", {}),
        ("Lista de desejo", {"status": GameStatus.WANT_TO_PLAY.value}),
        ("Jogando", {"status": GameStatus.PLAYING.value}),
        ("Pausados", {"status": GameStatus.PAUSED.value}),
        ("Concluídos", {"status": GameStatus.COMPLETED.value}),
        ("Prioridade alta", {"priority": Priority.HIGH.value}),
    ]

    current: dict[str, str] = {}
    if selected_status is not None:
        current["status"] = selected_status.value
    if selected_priority is not None:
        current["priority"] = selected_priority.value
    if selected_platform_id is not None:
        current["platform_id"] = str(selected_platform_id)
    if selected_genre is not None:
        current["genre"] = selected_genre
    if query is not None:
        current["q"] = query

    presets: list[dict] = []
    for label, params in definitions:
        href = LIBRARY_URL + (f"?{urlencode(params)}" if params else "")
        presets.append({"label": label, "href": href, "active": params == current})
    return presets


@router.post("/minha-biblioteca/adicionar")
def library_add(
    player: CurrentPlayer,
    game_id: int = Form(...),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    game = db.get(Game, game_id)
    if game is None:
        return RedirectResponse(url=LIBRARY_URL, status_code=303)

    entry = _get_entry(db, player.id, game.id)
    if entry is None:
        entry = UserGame(user_id=player.id, game_id=game.id, status=GameStatus.WANT_TO_PLAY)
        db.add(entry)
        db.commit()
        db.refresh(entry)
    return RedirectResponse(url=LIBRARY_URL, status_code=303)


@router.get("/minha-biblioteca/{game_id}", response_class=HTMLResponse)
def library_entry_page(
    game_id: int,
    request: Request,
    player: CurrentPlayer,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    entry = _get_entry(db, player.id, game_id)
    if entry is None:
        return _not_found(request, player)
    return templates.TemplateResponse(
        request,
        "web/library_entry.html",
        _context(
            request,
            active="/minha-biblioteca",
            player=player,
            entry=entry,
            statuses=list(GameStatus),
            priorities=list(Priority),
            platforms=list(db.scalars(select(Platform).order_by(Platform.name)).all()),
        ),
    )


@router.post("/minha-biblioteca/{game_id}")
def library_entry_update(
    game_id: int,
    player: CurrentPlayer,
    status: str = Form(...),
    platform_id: str = Form(""),
    priority: str = Form(""),
    progress: str = Form("0"),
    private_note: str = Form(""),
    platinum: str | None = Form(None),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    entry = _get_entry(db, player.id, game_id)
    if entry is None:
        return RedirectResponse(url=LIBRARY_URL, status_code=303)

    new_status = _parse_enum(GameStatus, status) or entry.status
    entry.status = new_status
    _apply_status_dates(entry, new_status)

    entry.platform_id = int(platform_id) if platform_id.strip().isdigit() else None
    entry.priority = _parse_enum(Priority, priority)
    entry.progress = max(0, min(100, int(progress) if progress.strip().lstrip("-").isdigit() else 0))
    entry.platinum_achieved = platinum is not None
    note = private_note.strip()
    entry.private_note = note[:1000] or None

    db.commit()
    return RedirectResponse(url=LIBRARY_URL, status_code=303)


@router.post("/minha-biblioteca/{game_id}/remover")
def library_remove(
    game_id: int,
    player: CurrentPlayer,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    entry = _get_entry(db, player.id, game_id)
    if entry is not None:
        db.delete(entry)
        db.commit()
    return RedirectResponse(url=LIBRARY_URL, status_code=303)
