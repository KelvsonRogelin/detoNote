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
from urllib.parse import quote, urlencode, urlsplit
from xml.etree import ElementTree

import qrcode
import qrcode.image.svg
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.catalog import new_release_range
from app.core.challenges import (
    checkin_stats,
    compute_end_date,
    default_title,
    participant_progress,
    progress_for,
    register_checkin,
    sync_challenges,
    today,
)
from app.core.config import BASE_DIR, settings
from app.core import challenge_shares as challenge_shares_core
from app.core import friends as friends_core
from app.core import notifications as notifications_core
from app.core import usernames
from app.core.genres import catalog_genres, genre_variants
from app.core.library import status_after_purchase
from app.core.markdown import render_markdown
from app.core.password_reset import (
    build_password_reset_path,
    is_password_reset_token_valid,
    prepare_password_reset,
    reset_password,
    send_password_reset_email,
)
from app.core.releases import current_release
from app.core.security import hash_password, verify_password
from app.core.uploads import remove_support_attachment, save_support_attachment
from app.db.session import get_db
from app.models import (
    PRIORITY_ORDER,
    Challenge,
    ChallengeGame,
    ChallengeShare,
    ChallengeStatus,
    ChallengeUnit,
    Friendship,
    FriendshipStatus,
    Game,
    GamePlatform,
    GameStatus,
    Guide,
    GuideStatus,
    Notification,
    NotificationType,
    Platform,
    Priority,
    SupportRequest,
    SupportRequestStatus,
    SupportRequestType,
    User,
    UserGame,
)
from app.schemas import (
    ChallengeCreate,
    ChallengeInviteRead,
    ChallengeRead,
    PasswordResetRequest,
    UserCreate,
)
from app.web.deps import CurrentPlayer, OptionalPlayer
from app.web.session import create_player_cookie

TEMPLATES_DIR = Path(BASE_DIR) / "app" / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
# Conteudo dos guias e escrito em Markdown no backoffice e convertido aqui.
templates.env.filters["markdown"] = render_markdown

router = APIRouter(include_in_schema=False)

# Itens de navegacao do portal exibidos no header, na ordem.
# "Baixar o app" fica de fora porque ja existe o botao de destaque no header.
WEB_NAV: tuple[tuple[str, str], ...] = (
    ("Início", "/"),
    ("Catálogo", "/jogos"),
    ("Detonados", "/guias"),
    ("Doações", "/doacoes"),
)

# Navegacao exibida apenas para o jogador logado (continua o header).
PLAYER_NAV: tuple[tuple[str, str], ...] = (
    ("Biblioteca", "/minha-biblioteca"),
    ("Desafios", "/desafios"),
    ("Amigos", "/amigos"),
    ("Suporte", "/suporte"),
)

# Limite de itens exibidos nas listagens publicas (catalogo pequeno por ora).
LIST_LIMIT = 60

# Itens por pagina no catalogo de jogos (multiplo do grid de 3 colunas).
CATALOG_PAGE_SIZE = 24

SEO_ORIGIN = "https://detonote.com.br"
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
ROBOTS_CONTENT = """User-agent: *
Allow: /
Allow: /static/
Disallow: /admin
Disallow: /api/
Disallow: /minha-biblioteca
Disallow: /perfil
Disallow: /desafios
Disallow: /amigos
Disallow: /suporte
Disallow: /bem-vindo
Disallow: /escolher-username

Sitemap: https://detonote.com.br/sitemap.xml
"""
NOINDEX_PATHS = (
    "/entrar",
    "/criar-conta",
    "/esqueci-senha",
    "/redefinir-senha",
    "/minha-biblioteca",
    "/perfil",
    "/desafios",
    "/amigos",
    "/suporte",
    "/bem-vindo",
    "/escolher-username",
)

LOGIN_URL = "/entrar"
REGISTER_URL = "/criar-conta"
CATALOG_URL = "/jogos"
LIBRARY_URL = "/minha-biblioteca"
CHALLENGE_URL = "/desafios"
FRIENDS_URL = "/amigos"
SUPPORT_URL = "/suporte"
DONATION_URL = "/doacoes"
ONBOARDING_URL = "/bem-vindo"
USERNAME_URL = "/escolher-username"
PLAYER_COOKIE_MAX_AGE = 60 * 60 * 24 * 30  # 30 dias

STEPS = (
    ("1. Baixe o APK", "Toque em \"Baixar o app\" no seu celular Android (ou leia o QR Code)."),
    ("2. Permita a instalação", "Autorize instalar apps de fontes desconhecidas quando o Android pedir."),
    (
        "3. Acesse sua conta DetoNOTE",
        "Seus jogos e o progresso ficam na mesma conta e aparecem no portal e no app, sem precisar cadastrar tudo de novo.",
    ),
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


def _robots_for_path(path: str) -> str:
    normalized_path = path.rstrip("/") or "/"
    if any(
        normalized_path == prefix or normalized_path.startswith(f"{prefix}/")
        for prefix in NOINDEX_PATHS
    ):
        return "noindex, nofollow"
    return "index, follow"


def _public_image_url(image_url: str | None) -> str | None:
    if not image_url:
        return None
    if image_url.startswith("/static/"):
        return f"{SEO_ORIGIN}{image_url}"
    parsed = urlsplit(image_url)
    if parsed.scheme == "https" and parsed.netloc:
        return image_url
    return None


def _website_schema() -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "DetoNOTE",
        "url": f"{SEO_ORIGIN}/",
        "description": "Organize seu backlog, acompanhe o progresso e encontre detonados passo a passo.",
        "inLanguage": "pt-BR",
    }


def _video_game_schema(game: Game) -> dict:
    schema = {
        "@context": "https://schema.org",
        "@type": "VideoGame",
        "name": game.title,
        "url": f"{SEO_ORIGIN}/jogos/{quote(game.slug, safe='-')}",
    }
    if game.description:
        schema["description"] = game.description
    if game.genre:
        schema["genre"] = game.genre
    if game.release_date:
        schema["datePublished"] = game.release_date.isoformat()
    platforms = list(dict.fromkeys(link.platform.name for link in game.platforms))
    if platforms:
        schema["gamePlatform"] = platforms
    image_url = _public_image_url(game.cover_url)
    if image_url:
        schema["image"] = image_url
    return schema


def _guide_schema(guide: Guide) -> dict:
    canonical_url = f"{SEO_ORIGIN}/guias/{quote(guide.slug, safe='-')}"
    schema = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": guide.title,
        "description": guide.summary or f"Detonado de {guide.game.title} no DetoNOTE.",
        "url": canonical_url,
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical_url},
        "about": {
            "@type": "VideoGame",
            "name": guide.game.title,
            "url": f"{SEO_ORIGIN}/jogos/{quote(guide.game.slug, safe='-')}",
        },
        "inLanguage": "pt-BR",
    }
    image_url = _public_image_url(guide.game.cover_url)
    if image_url:
        schema["image"] = image_url
    return schema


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


# O catalogo guarda generos em ASCII (ex.: "Acao"); exibimos com a grafia
# correta sem mexer nos dados nem no filtro, que continua comparando o valor
# bruto do banco.
GENRE_LABELS: dict[str, str] = {
    "acao": "Ação",
    "acao e aventura": "Ação e Aventura",
    "rpg de acao": "RPG de Ação",
    "estrategia": "Estratégia",
    "quebra-cabeca": "Quebra-Cabeça",
    "simulacao": "Simulação",
    "sobrevivencia": "Sobrevivência",
}


def _genre_label(value: str | None) -> str:
    """Rotulo de genero legivel (mantem o valor quando nao ha traducao)."""
    if not value:
        return value or ""
    return GENRE_LABELS.get(value.strip().lower(), value)


# Identidade visual por jogo: um gradiente estavel derivado do titulo, para o
# mesmo jogo manter sempre a mesma cor de capa em qualquer pagina.
COVER_GRADIENTS: tuple[str, ...] = (
    "from-brand/40 to-accent/20",
    "from-accent/30 to-brand/20",
    "from-success/30 to-brand/20",
    "from-warning/30 to-brand/20",
    "from-danger/30 to-brand/20",
    "from-info/30 to-brand/20",
)


def _cover_gradient(seed: str | None) -> str:
    """Gradiente estavel (mesmo jogo -> mesma capa) a partir de um texto."""
    digest = sum(ord(char) for char in (seed or "")) % len(COVER_GRADIENTS)
    return COVER_GRADIENTS[digest]


templates.env.filters["genre_label"] = _genre_label
templates.env.globals["cover_gradient"] = _cover_gradient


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
        "canonical_url": f"{SEO_ORIGIN}{request.url.path}",
        "robots_content": _robots_for_path(request.url.path),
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
        _context(request, active="", player=player, robots_content="noindex, nofollow"),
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


def _player_redirect(user: User, next: str) -> RedirectResponse:
    """Redireciona o jogador recem logado para o destino pedido.

    No primeiro acesso (onboarding ainda nao visto) manda para o tutorial.
    Contas antigas sem username vao para a tela que pede o username. Em ambos
    os casos o destino original vai em ``next`` para retomar depois.
    """
    target = _safe_next(next)
    if user.onboarding_seen_at is None:
        target = f"{ONBOARDING_URL}?next={quote(target)}"
    elif user.username is None:
        target = f"{USERNAME_URL}?next={quote(target)}"
    response = RedirectResponse(url=target, status_code=303)
    _set_player_cookie(response, user.id)
    return response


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


@router.get("/robots.txt", response_class=PlainTextResponse)
def robots_txt() -> PlainTextResponse:
    return PlainTextResponse(ROBOTS_CONTENT)


@router.get("/sitemap.xml")
def sitemap_xml(db: Session = Depends(get_db)) -> Response:
    """Gera o sitemap apenas com páginas públicas que existem no banco."""
    ElementTree.register_namespace("", SITEMAP_NAMESPACE)
    urlset = ElementTree.Element(f"{{{SITEMAP_NAMESPACE}}}urlset")
    paths = ["/", "/baixar", "/jogos", "/guias", "/doacoes"]
    paths.extend(
        f"/jogos/{quote(slug, safe='-')}"
        for slug in db.scalars(select(Game.slug).order_by(Game.slug)).all()
        if slug
    )
    paths.extend(
        f"/guias/{quote(slug, safe='-')}"
        for slug in db.scalars(
            select(Guide.slug)
            .where(Guide.status == GuideStatus.PUBLISHED)
            .order_by(Guide.slug)
        ).all()
        if slug
    )

    seen: set[str] = set()
    for path in paths:
        location = f"{SEO_ORIGIN}{path}"
        if location in seen:
            continue
        seen.add(location)
        url_element = ElementTree.SubElement(urlset, f"{{{SITEMAP_NAMESPACE}}}url")
        ElementTree.SubElement(url_element, f"{{{SITEMAP_NAMESPACE}}}loc").text = location

    return Response(
        content=ElementTree.tostring(urlset, encoding="utf-8", xml_declaration=True),
        media_type="application/xml",
    )


@router.get("/", response_class=HTMLResponse)
def landing(
    request: Request, player: OptionalPlayer, db: Session = Depends(get_db)
) -> HTMLResponse:
    # Jogador novo que ja esta logado: leva para o onboarding (a dependencia
    # CurrentPlayer so cobre as paginas autenticadas, a landing e publica).
    if player is not None and player.onboarding_seen_at is None:
        return RedirectResponse(url=ONBOARDING_URL, status_code=303)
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
    featured_guides = db.scalars(
        select(Guide)
        .where(Guide.status == GuideStatus.PUBLISHED)
        .order_by(Guide.updated_at.desc(), Guide.id.desc())
        .limit(3)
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
        _context(
            request,
            active="/",
            player=player,
            featured=featured,
            featured_guides=featured_guides,
            stats=stats,
            structured_data=_website_schema(),
        ),
    )


@router.get("/baixar", response_class=HTMLResponse)
def download(
    request: Request,
    player: OptionalPlayer,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    # A versao entra como ?v= para o navegador (e qualquer cache no caminho)
    # nao continuar entregando o APK antigo depois de uma publicacao nova.
    download_url = settings.app_download_url
    release = current_release(db)
    if release:
        separator = "&" if "?" in download_url else "?"
        download_url = f"{download_url}{separator}v={quote(release.version, safe='')}"
    absolute_url = _absolute_url(request, download_url)
    return templates.TemplateResponse(
        request,
        "web/download.html",
        _context(
            request,
            active="/baixar",
            player=player,
            download_url=download_url,
            absolute_url=absolute_url,
            qr_svg=_qr_svg(absolute_url),
            steps=STEPS,
        ),
    )


@router.get("/doacoes", response_class=HTMLResponse)
def donations_page(request: Request, player: OptionalPlayer) -> HTMLResponse:
    """Pagina de doacoes: QR Code, link e o widget do LivePix."""
    return templates.TemplateResponse(
        request,
        "web/donations.html",
        _context(
            request,
            active=DONATION_URL,
            player=player,
            donation_url=settings.donation_url,
            donation_widget_url=settings.donation_widget_url,
            qr_svg=_qr_svg(settings.donation_url),
        ),
    )


# ---------------------------------------------------------------------------
# Catalogo publico (W2): lista com busca/filtros e detalhe do jogo
# ---------------------------------------------------------------------------


def _catalog_filters(db: Session) -> dict:
    return {
        "platforms": list(db.scalars(select(Platform).order_by(Platform.name)).all()),
        "genres": catalog_genres(db),
    }


def _page_numbers(current: int, total_pages: int, window: int = 7) -> list[int | None]:
    """Numeros de pagina a exibir no paginador; None representa as reticencias."""
    if total_pages <= window:
        return list(range(1, total_pages + 1))
    pages: list[int | None] = [1]
    start = max(2, current - 1)
    end = min(total_pages - 1, current + 1)
    if start > 2:
        pages.append(None)
    pages.extend(range(start, end + 1))
    if end < total_pages - 1:
        pages.append(None)
    pages.append(total_pages)
    return pages


@router.get("/jogos", response_class=HTMLResponse)
def games_catalog(
    request: Request,
    player: OptionalPlayer,
    q: str = "",
    platform_id: list[str] = Query(default=[]),
    genre: list[str] = Query(default=[]),
    new_releases: bool = False,
    sort: str = "asc",
    page: int = 1,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    term = q.strip()
    # Os filtros de plataforma e genero aceitam multipla selecao: o formulario
    # envia um valor por caixa marcada e ignoramos valores vazios/invalidos.
    platform_values = [int(value) for value in platform_id if value.strip().isdigit()]
    genre_values = [value.strip() for value in genre if value and value.strip()]

    stmt = select(Game)
    if term:
        stmt = stmt.where(func.lower(Game.title).like(f"%{term.lower()}%"))
    if genre_values:
        # Cada genero pode ter mais de uma grafia no banco (com/sem acento);
        # reunimos as grafias de todos os generos escolhidos (combinacao por OU).
        variants: set[str] = set()
        for value in genre_values:
            variants.update(item.lower() for item in genre_variants(db, value))
        stmt = stmt.where(func.lower(Game.genre).in_(variants))
    if platform_values:
        stmt = stmt.where(Game.platforms.any(GamePlatform.platform_id.in_(platform_values)))
    if new_releases:
        start, end = new_release_range()
        stmt = stmt.where(
            Game.release_date.is_not(None),
            Game.release_date >= start,
            Game.release_date <= end,
        )

    # Ordenação alfabética pelo título (crescente por padrão).
    order = Game.title.desc() if sort == "desc" else Game.title.asc()

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    total_pages = max(1, -(-total // CATALOG_PAGE_SIZE))  # divisao arredondada para cima
    current_page = min(max(page, 1), total_pages)
    games = list(
        db.scalars(
            stmt.order_by(order)
            .offset((current_page - 1) * CATALOG_PAGE_SIZE)
            .limit(CATALOG_PAGE_SIZE)
        ).all()
    )

    # Ids dos jogos que o jogador ja tem, para os cards mostrarem "na biblioteca".
    library_game_ids: set[int] = set()
    if player is not None:
        library_game_ids = set(
            db.scalars(select(UserGame.game_id).where(UserGame.user_id == player.id)).all()
        )

    canonical_url = f"{SEO_ORIGIN}/jogos"
    if (
        current_page > 1
        and not term
        and not platform_values
        and not genre_values
        and not new_releases
    ):
        canonical_url = f"{SEO_ORIGIN}/jogos?page={current_page}"

    context = _context(
        request,
        active="/jogos",
        player=player,
        canonical_url=canonical_url,
        games=games,
        total=total,
        page=current_page,
        total_pages=total_pages,
        page_numbers=_page_numbers(current_page, total_pages),
        library_game_ids=library_game_ids,
        q=term,
        selected_platforms=platform_values,
        selected_genres=genre_values,
        selected_sort="desc" if sort == "desc" else "asc",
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

    # "Voltar ao catalogo" retorna ao mesmo ponto (pagina/filtros) de onde o
    # jogador abriu o detalhe; sem origem valida cai no catalogo limpo.
    back_url = _safe_next(request.query_params.get("next"), CATALOG_URL)
    if not back_url.startswith(CATALOG_URL):
        back_url = CATALOG_URL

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
            back_url=back_url,
            seo_image_url=_public_image_url(game.cover_url),
            structured_data=_video_game_schema(game),
        ),
    )


@router.post("/jogos/{slug}/comprado")
def game_toggle_purchased(
    slug: str,
    player: CurrentPlayer,
    purchased: str | None = Form(None),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """Marca/desmarca "Comprado" no detalhe do jogo (paridade com o app).

    Marcar um jogo que ainda nao esta na biblioteca cria a entrada na hora,
    exatamente como o check do app mobile faz. Comprado e ainda na "Lista de
    desejo" entra direto na fila da biblioteca ("Na fila"); status ja
    iniciados sao preservados.
    """
    game = db.scalar(select(Game).where(Game.slug == slug))
    if game is None:
        return RedirectResponse(url="/jogos", status_code=303)

    marked = purchased is not None
    entry = _get_entry(db, player.id, game.id)
    if entry is None:
        if marked:
            db.add(
                UserGame(
                    user_id=player.id,
                    game_id=game.id,
                    status=status_after_purchase(GameStatus.WANT_TO_PLAY),
                    purchased=True,
                )
            )
            db.commit()
    else:
        entry.purchased = marked
        if marked:
            entry.status = status_after_purchase(entry.status)
        db.commit()
    return RedirectResponse(url=f"/jogos/{slug}", status_code=303)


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
        _context(
            request,
            active="/guias",
            player=player,
            guide=guide,
            sections=guide.sections,
            seo_image_url=_public_image_url(guide.game.cover_url),
            structured_data=_guide_schema(guide),
        ),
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


@router.get("/esqueci-senha", response_class=HTMLResponse)
def forgot_password_form(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "web/forgot_password.html",
        _context(request, active="/entrar", sent=False, reset_path=None),
    )


@router.post("/esqueci-senha", response_class=HTMLResponse)
def forgot_password_submit(
    request: Request,
    background_tasks: BackgroundTasks,
    email: str = Form(...),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    reset_path: str | None = None
    try:
        payload = PasswordResetRequest(email=email)
    except ValidationError:
        # A resposta continua generica para nao revelar contas cadastradas.
        pass
    else:
        delivery = prepare_password_reset(db, str(payload.email))
        if delivery is not None:
            background_tasks.add_task(send_password_reset_email, *delivery)
            # Atalho de desenvolvimento: o link tambem aparece na tela,
            # dispensando SMTP. Desligado em producao.
            if settings.password_reset_show_link:
                reset_path = build_password_reset_path(delivery[1])

    response = templates.TemplateResponse(
        request,
        "web/forgot_password.html",
        _context(request, active="/entrar", sent=True, reset_path=reset_path),
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/redefinir-senha", response_class=HTMLResponse)
def reset_password_form(
    request: Request,
    token: str = "",
    db: Session = Depends(get_db),
) -> HTMLResponse:
    valid = is_password_reset_token_valid(db, token)
    response = templates.TemplateResponse(
        request,
        "web/reset_password.html",
        _context(request, active="/entrar", token=token, valid=valid, error=None),
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@router.post("/redefinir-senha", response_class=HTMLResponse)
def reset_password_submit(
    request: Request,
    token: str = Form(...),
    new_password: str = Form(..., min_length=8, max_length=128),
    confirm_password: str = Form(..., min_length=8, max_length=128),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    if new_password != confirm_password:
        error = "A confirmação não corresponde à nova senha."
    elif not reset_password(db, token, new_password):
        error = "Este link é inválido ou expirou. Solicite um novo."
    else:
        return RedirectResponse(url="/entrar?senha=alterada", status_code=303)

    valid = is_password_reset_token_valid(db, token)
    response = templates.TemplateResponse(
        request,
        "web/reset_password.html",
        _context(request, active="/entrar", token=token, valid=valid, error=error),
        status_code=400 if not valid else 200,
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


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

    return _player_redirect(user, next)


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
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    next: str = Form(""),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    email = email.strip().lower()
    form = {"name": name, "username": username, "email": email, "next": next}

    try:
        data = UserCreate(name=name, username=username, email=email, password=password)
    except ValidationError:
        return templates.TemplateResponse(
            request,
            "web/register.html",
            _context(
                request,
                active="/criar-conta",
                error=(
                    "Confira os dados: nome (2+), username válido, e-mail válido "
                    "e senha com 8+ caracteres."
                ),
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

    if usernames.is_taken(db, data.username):
        return templates.TemplateResponse(
            request,
            "web/register.html",
            _context(
                request,
                active="/criar-conta",
                error="Este username já está em uso. Escolha outro.",
                **form,
            ),
            status_code=409,
        )

    user = User(
        name=data.name.strip(),
        username=data.username,
        email=data.email,
        password_hash=hash_password(data.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return _player_redirect(user, next)


@router.post("/sair")
def logout() -> RedirectResponse:
    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie(settings.player_session_cookie_name)
    return response


# ---------------------------------------------------------------------------
# Escolha do username: etapa obrigatoria para contas antigas (sem username)
# ---------------------------------------------------------------------------


def _render_choose_username(
    request: Request,
    player: User,
    *,
    next: str = "",
    error: str | None = None,
    username: str = "",
    status_code: int = 200,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "web/choose_username.html",
        _context(
            request,
            active="/perfil",
            player=player,
            next=_safe_next(next),
            error=error,
            username=username,
        ),
        status_code=status_code,
    )


@router.get("/escolher-username", response_class=HTMLResponse)
def choose_username_form(
    request: Request, player: CurrentPlayer, next: str = ""
) -> HTMLResponse:
    """Pagina bloqueante exibida no login enquanto o jogador nao tem username."""
    if player.username is not None:
        return RedirectResponse(url=_safe_next(next), status_code=303)
    return _render_choose_username(request, player, next=next)


@router.post("/escolher-username/definir", response_class=HTMLResponse)
def choose_username_submit(
    request: Request,
    player: CurrentPlayer,
    username: str = Form(...),
    next: str = Form(""),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Valida o username escolhido; em caso de conflito devolve o aviso na tela."""
    try:
        chosen = usernames.validate_available(db, username, exclude_user_id=player.id)
    except usernames.UsernameError as problem:
        return _render_choose_username(
            request,
            player,
            next=next,
            error=problem.message,
            username=username,
            status_code=problem.status_code,
        )

    player.username = chosen
    db.commit()
    return _player_redirect(player, next)


@router.get("/escolher-username/disponivel", response_class=HTMLResponse)
def username_availability(
    request: Request, username: str = "", db: Session = Depends(get_db)
) -> HTMLResponse:
    """Fragmento HTMX de feedback em tempo real (usado no cadastro e na escolha)."""
    value = username.strip()
    if not value:
        return templates.TemplateResponse(
            request, "web/_username_status.html", {"status": "empty"}
        )
    try:
        usernames.validate_format(value)
    except usernames.UsernameError as problem:
        return templates.TemplateResponse(
            request,
            "web/_username_status.html",
            {"status": "error", "message": problem.message},
        )
    if usernames.is_taken(db, value):
        return templates.TemplateResponse(
            request,
            "web/_username_status.html",
            {"status": "taken", "message": "Este username já está em uso. Escolha outro."},
        )
    return templates.TemplateResponse(
        request, "web/_username_status.html", {"status": "ok", "username": value}
    )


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


# ---------------------------------------------------------------------------
# Onboarding: tutorial do primeiro acesso (tambem acessivel pelo Perfil)
# ---------------------------------------------------------------------------


@router.get("/bem-vindo", response_class=HTMLResponse)
def onboarding(request: Request, player: CurrentPlayer, next: str = "") -> HTMLResponse:
    """Passo a passo exibido no primeiro acesso e disponivel para rever."""
    return templates.TemplateResponse(
        request,
        "web/onboarding.html",
        _context(
            request,
            active="/perfil",
            player=player,
            next=_safe_next(next) if next else LIBRARY_URL,
        ),
    )


@router.post("/bem-vindo/concluir")
def onboarding_complete(
    player: CurrentPlayer,
    next: str = Form(""),
    action: str = Form("start"),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """Marca o onboarding como visto na conta e leva o jogador ao destino.

    `action=skip` (botao "Pular") devolve o jogador para o inicio; nos demais
    casos ele segue para o destino original (biblioteca por padrao).
    """
    if player.onboarding_seen_at is None:
        player.onboarding_seen_at = datetime.now(timezone.utc)
        db.commit()
    target = "/" if action == "skip" else _safe_next(next)
    return RedirectResponse(url=target, status_code=303)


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


@router.post("/perfil/excluir-conta")
def profile_delete_account(
    player: CurrentPlayer,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """Exclui a conta e os dados pessoais do jogador autenticado."""
    attachments = [
        request.attachment_url
        for request in player.support_requests
        if request.attachment_url
    ]
    db.delete(player)
    db.commit()
    for attachment_url in attachments:
        remove_support_attachment(attachment_url)

    response = RedirectResponse(url="/entrar?conta=excluida", status_code=303)
    response.delete_cookie(settings.player_session_cookie_name)
    return response


# ---------------------------------------------------------------------------
# Suporte (W6): relatar bug ou solicitar inclusao de jogo
# ---------------------------------------------------------------------------


def _my_support_requests(db: Session, player: User) -> list[SupportRequest]:
    return list(
        db.scalars(
            select(SupportRequest)
            .where(SupportRequest.user_id == player.id)
            .order_by(SupportRequest.created_at.desc(), SupportRequest.id.desc())
        ).all()
    )


def _render_support(
    request: Request,
    player: User,
    db: Session,
    *,
    error: str | None = None,
    form: dict[str, str] | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    fields = dict(form or {})
    # Permite chegar do Perfil com o tipo ja escolhido (ex.: /suporte?tipo=bug).
    requested_type = request.query_params.get("tipo")
    requested_game = request.query_params.get("jogo", "").strip()[:140]
    if "type" not in fields:
        if requested_type in {item.value for item in SupportRequestType}:
            fields["type"] = requested_type
        elif requested_game:
            fields["type"] = SupportRequestType.GAME_REQUEST.value
    if requested_game:
        fields.setdefault("subject", f"Incluir jogo: {requested_game}"[:160])
        fields.setdefault(
            "message",
            f"Gostaria de solicitar a inclusão do jogo {requested_game} no catálogo do DetoNOTE.",
        )
    return templates.TemplateResponse(
        request,
        "web/support.html",
        _context(
            request,
            active=SUPPORT_URL,
            player=player,
            requests=_my_support_requests(db, player),
            support_types=list(SupportRequestType),
            error=error,
            form=fields,
        ),
        status_code=status_code,
    )


@router.get("/suporte", response_class=HTMLResponse)
def support_page(
    request: Request, player: CurrentPlayer, db: Session = Depends(get_db)
) -> HTMLResponse:
    return _render_support(request, player, db)


@router.post("/suporte", response_class=HTMLResponse)
def support_submit(
    request: Request,
    player: CurrentPlayer,
    type: str = Form(...),
    subject: str = Form(...),
    message: str = Form(...),
    attachment: UploadFile | None = File(None),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Abre um chamado de suporte: relatar bug, pedir jogo ou tirar duvidas."""
    form = {"type": type, "subject": subject, "message": message}

    def error(text: str) -> HTMLResponse:
        return _render_support(request, player, db, error=text, form=form, status_code=400)

    try:
        request_type = SupportRequestType(type)
    except ValueError:
        return error("Escolha o tipo de solicitação.")

    subject_clean = subject.strip()
    message_clean = message.strip()
    if len(subject_clean) < 3:
        return error("Descreva o assunto com pelo menos 3 caracteres.")
    if len(message_clean) < 10:
        return error("Detalhe sua solicitação com pelo menos 10 caracteres.")

    try:
        attachment_url = save_support_attachment(attachment)
    except ValueError as problem:
        return error(str(problem))

    db.add(
        SupportRequest(
            user_id=player.id,
            type=request_type,
            subject=subject_clean[:160],
            message=message_clean,
            attachment_url=attachment_url,
            status=SupportRequestStatus.OPEN,
        )
    )
    db.commit()
    return RedirectResponse(url="/suporte?enviado=ok", status_code=303)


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
        ("Na fila", {"status": GameStatus.BACKLOG.value}),
        ("Jogando", {"status": GameStatus.PLAYING.value}),
        ("Pausados", {"status": GameStatus.PAUSED.value}),
        ("Concluídos", {"status": GameStatus.COMPLETED.value}),
        ("Abandonado", {"status": GameStatus.DROPPED.value}),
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
    next: str = Form(""),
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
    return RedirectResponse(url=_safe_next(next), status_code=303)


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
    # Ofertas de compra do jogo, para a secao "Onde comprar" (igual ao app).
    offers = sorted(
        entry.game.active_offers,
        key=lambda offer: (offer.price_cents is None, offer.price_cents or 0, offer.store.lower()),
    )
    best_offer_id = next((offer.id for offer in offers if offer.price_cents is not None), None)
    return templates.TemplateResponse(
        request,
        "web/library_entry.html",
        _context(
            request,
            active="/minha-biblioteca",
            player=player,
            entry=entry,
            offers=offers,
            best_offer_id=best_offer_id,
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
    purchased: str | None = Form(None),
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
    entry.purchased = purchased is not None
    note = private_note.strip()
    entry.private_note = note[:1000] or None

    db.commit()
    return RedirectResponse(url=LIBRARY_URL, status_code=303)


@router.post("/minha-biblioteca/{game_id}/remover")
def library_remove(
    game_id: int,
    player: CurrentPlayer,
    next: str = Form(""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    entry = _get_entry(db, player.id, game_id)
    if entry is not None:
        db.delete(entry)
        db.commit()
    return RedirectResponse(url=_safe_next(next), status_code=303)


# ---------------------------------------------------------------------------
# Desafios (metas de jogos zerados em um periodo) e check-in diario
# ---------------------------------------------------------------------------


def _get_challenge(db: Session, user_id: int, challenge_id: int) -> Challenge | None:
    return db.scalar(
        select(Challenge).where(Challenge.id == challenge_id, Challenge.user_id == user_id)
    )


def _challenge_cards(
    db: Session, challenges: list[Challenge], *, viewer_id: int
) -> list[ChallengeRead]:
    """Cards com o progresso do jogador e o placar dos participantes."""
    reference = today()
    sync_challenges(db, challenges, reference=reference)
    return [
        ChallengeRead.build(
            challenge,
            progress=progress_for(db, challenge, viewer_id, reference=reference),
            reference=reference,
            viewer_id=viewer_id,
            participants=participant_progress(db, challenge, reference=reference),
        )
        for challenge in challenges
    ]


@router.get("/desafios", response_class=HTMLResponse)
def player_challenges(
    request: Request,
    player: CurrentPlayer,
    erro: str = "",
    msg: str = "",
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Pagina de desafios: progresso derivado da biblioteca + check-in do dia."""
    challenges = challenge_shares_core.visible_challenges(db, player.id)
    cards = _challenge_cards(db, challenges, viewer_id=player.id)
    invites = [
        ChallengeInviteRead.build(share)
        for share in challenge_shares_core.pending_invites(db, player.id)
    ]
    active_count = sum(1 for card in cards if card.status is ChallengeStatus.ACTIVE)
    completed_count = sum(1 for card in cards if card.status is ChallengeStatus.COMPLETED)

    # Jogos da biblioteca do jogador, para fixar nos desafios.
    library_games = list(
        db.scalars(
            select(Game)
            .join(UserGame, UserGame.game_id == Game.id)
            .where(UserGame.user_id == player.id)
            .order_by(Game.title)
        ).all()
    )

    return templates.TemplateResponse(
        request,
        "web/challenges.html",
        _context(
            request,
            active=CHALLENGE_URL,
            player=player,
            challenges=cards,
            invites=invites,
            friends=friends_core.list_friends(db, player.id),
            library_games=library_games,
            active_count=active_count,
            completed_count=completed_count,
            checkin=checkin_stats(db, player.id),
            units=list(ChallengeUnit),
            error=erro,
            error_msg=msg,
        ),
    )


@router.post("/desafios")
def challenge_create(
    player: CurrentPlayer,
    target_count: str = Form(""),
    duration_value: str = Form(""),
    duration_unit: str = Form(ChallengeUnit.MONTHS.value),
    title: str = Form(""),
    game_ids: list[str] = Form(default=[]),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """Cria um desafio. O periodo comeca hoje e usa a unidade escolhida."""

    def _as_int(value: str) -> int:
        value = value.strip()
        return int(value) if value.isdigit() else 0

    try:
        payload = ChallengeCreate(
            target_count=_as_int(target_count),
            duration_value=_as_int(duration_value),
            duration_unit=duration_unit,
            title=title.strip() or None,
        )
    except ValidationError:
        return RedirectResponse(url=f"{CHALLENGE_URL}?erro=dados", status_code=303)

    # Jogos fixados: sem repeticao, no maximo a meta, e so da biblioteca.
    pinned: list[int] = []
    for raw in game_ids:
        game_id = _as_int(raw)
        if game_id and game_id not in pinned:
            pinned.append(game_id)
    owned = (
        set(
            db.scalars(
                select(UserGame.game_id).where(
                    UserGame.user_id == player.id, UserGame.game_id.in_(pinned)
                )
            ).all()
        )
        if pinned
        else set()
    )
    if len(pinned) > payload.target_count or any(g not in owned for g in pinned):
        return RedirectResponse(url=f"{CHALLENGE_URL}?erro=jogos", status_code=303)

    start = today()
    challenge = Challenge(
        user_id=player.id,
        title=payload.title
        or default_title(payload.target_count, payload.duration_value, payload.duration_unit),
        target_count=payload.target_count,
        start_date=start,
        end_date=compute_end_date(start, payload.duration_value, payload.duration_unit),
        status=ChallengeStatus.ACTIVE,
    )
    db.add(challenge)
    db.flush()
    for position, game_id in enumerate(pinned):
        db.add(ChallengeGame(challenge_id=challenge.id, game_id=game_id, position=position))
    db.commit()
    return RedirectResponse(url=CHALLENGE_URL, status_code=303)


@router.post("/desafios/{challenge_id}/cancelar")
def challenge_cancel(
    challenge_id: int, player: CurrentPlayer, db: Session = Depends(get_db)
) -> RedirectResponse:
    challenge = _get_challenge(db, player.id, challenge_id)
    if challenge is not None:
        challenge.status = ChallengeStatus.CANCELLED
        db.commit()
    return RedirectResponse(url=CHALLENGE_URL, status_code=303)


@router.post("/desafios/{challenge_id}/remover")
def challenge_remove(
    challenge_id: int, player: CurrentPlayer, db: Session = Depends(get_db)
) -> RedirectResponse:
    challenge = _get_challenge(db, player.id, challenge_id)
    if challenge is not None:
        db.delete(challenge)
        db.commit()
    return RedirectResponse(url=CHALLENGE_URL, status_code=303)


@router.post("/desafios/{challenge_id}/compartilhar")
def challenge_share(
    challenge_id: int,
    player: CurrentPlayer,
    username: str = Form(""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """Convida um amigo (pelo username) para participar do desafio."""
    challenge = _get_challenge(db, player.id, challenge_id)
    if challenge is None:
        return RedirectResponse(url=CHALLENGE_URL, status_code=303)
    try:
        challenge_shares_core.share_challenge(db, player, challenge, username)
    except challenge_shares_core.ChallengeShareError as problem:
        return RedirectResponse(
            url=f"{CHALLENGE_URL}?msg={quote(problem.message)}", status_code=303
        )
    return RedirectResponse(url=CHALLENGE_URL, status_code=303)


@router.post("/desafios/convites/{share_id}/aceitar")
def challenge_invite_accept(
    share_id: int, player: CurrentPlayer, db: Session = Depends(get_db)
) -> RedirectResponse:
    share = db.get(ChallengeShare, share_id)
    if share is not None and share.user_id == player.id:
        try:
            challenge_shares_core.respond_to_share(db, share, accept=True)
        except challenge_shares_core.ChallengeShareError:
            pass
    return RedirectResponse(url=CHALLENGE_URL, status_code=303)


@router.post("/desafios/convites/{share_id}/recusar")
def challenge_invite_decline(
    share_id: int, player: CurrentPlayer, db: Session = Depends(get_db)
) -> RedirectResponse:
    share = db.get(ChallengeShare, share_id)
    if share is not None and share.user_id == player.id:
        try:
            challenge_shares_core.respond_to_share(db, share, accept=False)
        except challenge_shares_core.ChallengeShareError:
            pass
    return RedirectResponse(url=CHALLENGE_URL, status_code=303)


@router.post("/desafios/{challenge_id}/sair")
def challenge_leave(
    challenge_id: int, player: CurrentPlayer, db: Session = Depends(get_db)
) -> RedirectResponse:
    """Sai de um desafio compartilhado que o jogador havia aceitado."""
    try:
        challenge_shares_core.leave_challenge(db, player.id, challenge_id)
    except challenge_shares_core.ChallengeShareError:
        pass
    return RedirectResponse(url=CHALLENGE_URL, status_code=303)


@router.post("/desafios/check-in")
def challenge_checkin(player: CurrentPlayer, db: Session = Depends(get_db)) -> RedirectResponse:
    """Marca "joguei hoje" (idempotente no mesmo dia)."""
    register_checkin(db, player.id)
    return RedirectResponse(url=CHALLENGE_URL, status_code=303)


# ---------------------------------------------------------------------------
# Amigos: pedidos por username, aceite/recusa e visita à biblioteca do amigo
# ---------------------------------------------------------------------------


def _render_friends(
    request: Request,
    player: User,
    db: Session,
    *,
    error: str | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "web/friends.html",
        _context(
            request,
            active=FRIENDS_URL,
            player=player,
            friends=friends_core.list_friends(db, player.id),
            incoming=friends_core.incoming_requests(db, player.id),
            outgoing=friends_core.outgoing_requests(db, player.id),
            error=error,
        ),
        status_code=status_code,
    )


@router.get("/amigos", response_class=HTMLResponse)
def friends_page(
    request: Request, player: CurrentPlayer, db: Session = Depends(get_db)
) -> HTMLResponse:
    return _render_friends(request, player, db)


@router.post("/amigos/adicionar", response_class=HTMLResponse)
def friend_add(
    request: Request,
    player: CurrentPlayer,
    username: str = Form(...),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    """Envia um pedido de amizade pelo username do outro jogador."""
    try:
        friends_core.send_request(db, player, username)
    except friends_core.FriendError as problem:
        return _render_friends(request, player, db, error=problem.message, status_code=problem.status_code)
    return RedirectResponse(url=FRIENDS_URL, status_code=303)


@router.post("/amigos/{request_id}/aceitar")
def friend_accept(
    request_id: int, player: CurrentPlayer, db: Session = Depends(get_db)
) -> RedirectResponse:
    item = db.get(Friendship, request_id)
    if item is not None and item.addressee_id == player.id:
        try:
            friends_core.respond(db, item, accept=True)
        except friends_core.FriendError:
            pass
    return RedirectResponse(url=FRIENDS_URL, status_code=303)


@router.post("/amigos/{request_id}/recusar")
def friend_reject(
    request_id: int, player: CurrentPlayer, db: Session = Depends(get_db)
) -> RedirectResponse:
    item = db.get(Friendship, request_id)
    if item is not None and item.addressee_id == player.id:
        try:
            friends_core.respond(db, item, accept=False)
        except friends_core.FriendError:
            pass
    return RedirectResponse(url=FRIENDS_URL, status_code=303)


@router.post("/amigos/{friend_id}/remover")
def friend_remove(
    friend_id: int, player: CurrentPlayer, db: Session = Depends(get_db)
) -> RedirectResponse:
    try:
        friends_core.remove_friend(db, player.id, friend_id)
    except friends_core.FriendError:
        pass
    return RedirectResponse(url=FRIENDS_URL, status_code=303)


@router.get("/amigos/{friend_id}", response_class=HTMLResponse)
def friend_library(
    friend_id: int, request: Request, player: CurrentPlayer, db: Session = Depends(get_db)
) -> HTMLResponse:
    """Biblioteca de um amigo: status e progresso, sem a nota privada."""
    friend = db.get(User, friend_id)
    if friend is None or not friends_core.are_friends(db, player.id, friend_id):
        return _not_found(request, player)

    entries = list(
        db.scalars(
            select(UserGame)
            .where(UserGame.user_id == friend_id)
            .order_by(PRIORITY_ORDER, UserGame.updated_at.desc(), UserGame.id.desc())
        ).all()
    )
    return templates.TemplateResponse(
        request,
        "web/friend_library.html",
        _context(
            request,
            active=FRIENDS_URL,
            player=player,
            friend=friend,
            entries=entries,
        ),
    )


# ---------------------------------------------------------------------------
# Notificações: sino do header (HTMX) + marcar como lidas
# ---------------------------------------------------------------------------


def _notification_bell_context(request: Request, player: User, db: Session) -> dict:
    """Dados do sino, checando os lançamentos da lista de desejos ao abrir."""
    notifications_core.sync_wishlist_releases(db, player.id)
    return {
        "notifications": notifications_core.latest(db, player.id),
        "unread": notifications_core.unread_count(db, player.id),
    }


@router.get("/notificacoes/feed", response_class=HTMLResponse)
def notifications_feed(
    request: Request, player: CurrentPlayer, db: Session = Depends(get_db)
) -> HTMLResponse:
    """Parcial do sino carregada no header (badge + lista)."""
    return templates.TemplateResponse(
        request,
        "web/_notification_bell.html",
        _notification_bell_context(request, player, db),
    )


@router.post("/notificacoes/marcar-todas", response_class=HTMLResponse)
def notifications_mark_all(
    request: Request, player: CurrentPlayer, db: Session = Depends(get_db)
) -> HTMLResponse:
    notifications_core.mark_all_read(db, player.id)
    return templates.TemplateResponse(
        request,
        "web/_notification_bell.html",
        _notification_bell_context(request, player, db),
    )


@router.post("/notificacoes/{notification_id}/lida")
def notification_read(
    notification_id: int,
    player: CurrentPlayer,
    next: str = Form(""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    notifications_core.mark_read(db, player.id, notification_id)
    return RedirectResponse(url=_safe_next(next, "/"), status_code=303)
