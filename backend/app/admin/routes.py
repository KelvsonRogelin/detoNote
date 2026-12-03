"""Backoffice web (Jinja2 + HTMX) para gerenciar catálogo, jogos e guias."""

import re
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.admin.deps import CurrentAdmin
from app.admin.session import create_session_cookie
from app.core.config import BASE_DIR, settings
from app.core.releases import APK_URL_PATH, MAX_APK_BYTES, current_release, publish_release, save_apk
from app.core.security import verify_password
from app.db.session import get_db
from app.models import (
    Edition,
    Game,
    GameOffer,
    GamePlatform,
    Genre,
    Guide,
    GuideSection,
    GuideStatus,
    GuideType,
    Platform,
    SpoilerLevel,
    SupportRequest,
    SupportRequestStatus,
    SupportRequestType,
    User,
    UserGame,
)

TEMPLATES_DIR = Path(BASE_DIR) / "app" / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(prefix="/admin", include_in_schema=False)

LOGIN_URL = "/admin/login"
GAMES_URL = "/admin/jogos"
PLATFORMS_URL = "/admin/plataformas"
GENRES_URL = "/admin/generos"
EDITIONS_URL = "/admin/edicoes"
SUPPORT_URL = "/admin/suporte"
APP_URL = "/admin/app"
MAX_COVER_BYTES = 5 * 1024 * 1024
COVER_DIRECTORY = Path(BASE_DIR) / "app" / "static" / "img" / "games"

# Jogos por pagina na listagem do backoffice.
GAMES_PAGE_SIZE = 50


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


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


def _redirect(url: str, *, flash: str | None = None, level: str = "success") -> RedirectResponse:
    """Redireciona (padrao POST/Redirect/GET) levando o aviso de retorno na query string.

    O layout lê ``flash``/``level`` e exibe o aviso como toast; o parametro e
    removido da URL pelo proprio front apos a exibicao.
    """
    if flash:
        separator = "&" if "?" in url else "?"
        url = f"{url}{separator}{urlencode({'flash': flash, 'level': level})}"
    return RedirectResponse(url=url, status_code=303)


def _clean(value: str | None) -> str | None:
    """Normaliza campos opcionais de formulario: vazio vira None."""
    if value is None:
        return None
    value = value.strip()
    return value or None


def _parse_date(value: str | None) -> date | None:
    value = _clean(value)
    if value is None:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _parse_int(value: str | None) -> int | None:
    value = _clean(value)
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _parse_price(value: str | None) -> int | None:
    """Converte um preco digitado (ex.: "199,90" ou "R$ 1.234,56") em centavos."""
    raw = _clean(value)
    if raw is None:
        return None
    raw = raw.replace("R$", "").replace(" ", "")
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    try:
        cents = round(float(raw) * 100)
    except ValueError:
        return None
    return max(cents, 0)


def _clean_currency(value: str | None) -> str:
    """Codigo ISO de moeda (3 letras); cai para BRL quando invalido."""
    raw = (_clean(value) or "BRL").upper()
    return raw if len(raw) == 3 else "BRL"


def _slugify(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    return slug or "jogo"


def _unique_slug(db: Session, base: str, *, exclude_id: int | None = None) -> str:
    """Gera um slug unico, acrescentando -2, -3... quando necessario."""
    root = _slugify(base)
    candidate, counter = root, 2
    while True:
        stmt = select(Game.id).where(Game.slug == candidate)
        if exclude_id is not None:
            stmt = stmt.where(Game.id != exclude_id)
        if db.scalar(stmt) is None:
            return candidate
        candidate = f"{root}-{counter}"
        counter += 1


def _unique_guide_slug(db: Session, base: str, *, exclude_id: int | None = None) -> str:
    root = _slugify(base)
    candidate, counter = root, 2
    while True:
        stmt = select(Guide.id).where(Guide.slug == candidate)
        if exclude_id is not None:
            stmt = stmt.where(Guide.id != exclude_id)
        if db.scalar(stmt) is None:
            return candidate
        candidate = f"{root}-{counter}"
        counter += 1


# Nome gerado por `_save_game_cover` (32 hexadecimais + extensao). Identificar
# esse padrao permite apagar apenas capas enviadas pelo backoffice, sem tocar
# nas capas de exemplo versionadas no repositorio.
UPLOADED_COVER_PATTERN = re.compile(r"^[0-9a-f]{32}\.(?:jpg|jpeg|png|webp)$")


def _save_game_cover(upload: UploadFile | None) -> str | None:
    """Valida e salva uma capa local com nome aleatorio e extensao confiavel."""
    if upload is None or not upload.filename:
        return None

    content = upload.file.read(MAX_COVER_BYTES + 1)
    if len(content) > MAX_COVER_BYTES:
        raise ValueError("A imagem deve ter no máximo 5 MB.")

    if content.startswith(b"\xff\xd8\xff"):
        extension = "jpg"
    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
        extension = "png"
    elif len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        extension = "webp"
    else:
        raise ValueError("Envie uma imagem JPG, PNG ou WebP válida.")

    COVER_DIRECTORY.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.{extension}"
    (COVER_DIRECTORY / filename).write_bytes(content)
    return f"/static/img/games/{filename}"


def _remove_game_cover(
    db: Session, cover_url: str | None, *, exclude_game_id: int | None = None
) -> None:
    """Apaga do disco uma capa enviada pelo backoffice que ficou orfa.

    So remove arquivos com o padrao gerado por `_save_game_cover`, dentro de
    COVER_DIRECTORY e que nao esteja mais referenciado por outro jogo. Capas de
    exemplo do repositorio, URLs externas e nomes fora do padrao sao preservados.
    """
    if not cover_url or not cover_url.startswith("/static/img/games/"):
        return
    filename = cover_url.rsplit("/", 1)[-1]
    if not UPLOADED_COVER_PATTERN.fullmatch(filename):
        return

    directory = COVER_DIRECTORY.resolve()
    path = (COVER_DIRECTORY / filename).resolve()
    if path.parent != directory:
        return

    stmt = select(Game.id).where(Game.cover_url == cover_url)
    if exclude_game_id is not None:
        stmt = stmt.where(Game.id != exclude_game_id)
    if db.scalar(stmt) is not None:
        return

    try:
        path.unlink(missing_ok=True)
    except OSError:
        # Falha ao remover o arquivo nao deve impedir a operacao principal.
        pass


def _all_platforms(db: Session) -> list[Platform]:
    return list(db.scalars(select(Platform).order_by(Platform.name)).all())


def _all_genres(db: Session) -> list[Genre]:
    return list(db.scalars(select(Genre).order_by(Genre.name)).all())


def _all_editions(db: Session) -> list[Edition]:
    return list(db.scalars(select(Edition).order_by(Edition.name)).all())


def _sync_platforms(db: Session, game: Game, platform_ids: list[int]) -> None:
    """Deixa as plataformas do jogo exatamente iguais as marcadas no formulario."""
    desired = set(platform_ids)
    current = {gp.platform_id: gp for gp in game.platforms}

    for platform_id, link in current.items():
        if platform_id not in desired:
            db.delete(link)
    for platform_id in desired - set(current):
        db.add(GamePlatform(game_id=game.id, platform_id=platform_id))
    db.flush()


def _game_form_context(
    db: Session,
    *,
    admin: User,
    game: Game | None,
    error: str | None = None,
    form: dict | None = None,
) -> dict:
    form = form or {}
    if "platform_ids" in form:
        selected = set(form["platform_ids"])
    elif game is not None:
        selected = {gp.platform_id for gp in game.platforms}
    else:
        selected = set()

    return {
        "admin": admin,
        "active": "games",
        "game": game,
        "all_platforms": _all_platforms(db),
        "all_genres": _all_genres(db),
        "all_editions": _all_editions(db),
        "selected_platforms": selected,
        "offers": game.offers if game is not None else [],
        "error": error,
        "form": form,
    }


def _guide_form_context(
    db: Session,
    *,
    admin: User,
    guide: Guide | None,
    error: str | None = None,
    form: dict | None = None,
) -> dict:
    form = form or {}
    if "game_id" in form:
        selected_game_id = _parse_int(form["game_id"])
    else:
        selected_game_id = guide.game_id if guide is not None else None
    return {
        "admin": admin,
        "active": "guides",
        "guide": guide,
        "games": list(db.scalars(select(Game).order_by(Game.title)).all()),
        "guide_types": list(GuideType),
        "guide_statuses": list(GuideStatus),
        "spoiler_levels": list(SpoilerLevel),
        "selected_game_id": selected_game_id,
        "error": error,
        "form": form,
    }


def _reorder_guide_sections(
    db: Session,
    guide_id: int,
    *,
    moved: GuideSection | None = None,
    requested_position: int | None = None,
) -> None:
    sections = list(
        db.scalars(
            select(GuideSection)
            .where(GuideSection.guide_id == guide_id)
            .order_by(GuideSection.position, GuideSection.id)
        ).all()
    )
    if moved is not None:
        sections = [section for section in sections if section.id != moved.id]
        position = requested_position or len(sections) + 1
        sections.insert(max(0, min(position - 1, len(sections))), moved)

    for index, section in enumerate(sections, start=1):
        section.position = -index
    db.flush()
    for index, section in enumerate(sections, start=1):
        section.position = index


# ---------------------------------------------------------------------------
# Autenticacao
# ---------------------------------------------------------------------------


@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "admin/login.html", {"error": None})


@router.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))

    if user is None or not verify_password(password, user.password_hash) or not user.is_admin:
        return templates.TemplateResponse(
            request,
            "admin/login.html",
            {"error": "Credenciais inválidas ou usuário sem acesso ao backoffice."},
            status_code=401,
        )

    response = RedirectResponse(url="/admin", status_code=303)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=create_session_cookie(user.id),
        httponly=True,
        samesite="lax",
        secure=not settings.debug,
        max_age=60 * 60 * 12,
    )
    return response


@router.post("/logout")
def logout() -> RedirectResponse:
    response = RedirectResponse(url=LOGIN_URL, status_code=303)
    response.delete_cookie(settings.session_cookie_name)
    return response


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, admin: CurrentAdmin, db: Session = Depends(get_db)) -> HTMLResponse:
    recent_games = db.scalars(select(Game).order_by(Game.created_at.desc(), Game.id.desc()).limit(5)).all()

    context = {
        "admin": admin,
        "active": "dashboard",
        "stats": {
            "games": _count(db, Game),
            "platforms": _count(db, Platform),
            "guides": _count(db, Guide),
            "published_guides": db.scalar(
                select(func.count()).select_from(Guide).where(Guide.status == GuideStatus.PUBLISHED)
            )
            or 0,
            "users": _count(db, User),
            "library_entries": _count(db, UserGame),
        },
        "recent_games": recent_games,
    }
    return templates.TemplateResponse(request, "admin/dashboard.html", context)


# ---------------------------------------------------------------------------
# App: publicacao do APK de release
# ---------------------------------------------------------------------------


def _app_context(admin: User, db: Session, **extra) -> dict:
    context = {
        "admin": admin,
        "active": "app",
        "release": current_release(db),
        "apk_path": APK_URL_PATH,
        "max_apk_mb": MAX_APK_BYTES // (1024 * 1024),
    }
    context.update(extra)
    return context


@router.get("/app", response_class=HTMLResponse)
def app_page(request: Request, admin: CurrentAdmin, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(request, "admin/app.html", _app_context(admin, db))


@router.post("/app", response_class=HTMLResponse)
def app_upload(
    request: Request,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
    version: str = Form(...),
    apk_file: UploadFile | None = File(None),
) -> Response:
    """Publica um APK novo: grava o arquivo e atualiza o registro da versao."""
    version = (version or "").strip()
    try:
        if not version:
            raise ValueError("Informe a versão do app.")
        size_bytes, sha256 = save_apk(apk_file)
    except ValueError as error:
        return templates.TemplateResponse(
            request,
            "admin/app.html",
            _app_context(admin, db, error=str(error)),
            status_code=400,
        )

    publish_release(
        db,
        version=version,
        size_bytes=size_bytes,
        sha256=sha256,
        uploaded_by=admin.name,
    )
    return _redirect(APP_URL, flash=f"APK {version} publicado. O link de download já aponta para esta versão.")


# ---------------------------------------------------------------------------
# Catalogo: jogos
# ---------------------------------------------------------------------------


@router.get("/jogos", response_class=HTMLResponse)
def games_page(
    request: Request,
    admin: CurrentAdmin,
    q: str = "",
    page: int = 1,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    term = _clean(q)
    stmt = select(Game)
    if term:
        stmt = stmt.where(func.lower(Game.title).like(f"%{term.lower()}%"))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    total_pages = max(1, -(-total // GAMES_PAGE_SIZE))  # divisao arredondada para cima
    current_page = min(max(page, 1), total_pages)
    games = db.scalars(
        stmt.order_by(Game.title)
        .offset((current_page - 1) * GAMES_PAGE_SIZE)
        .limit(GAMES_PAGE_SIZE)
    ).all()
    return templates.TemplateResponse(
        request,
        "admin/games.html",
        {
            "admin": admin,
            "active": "games",
            "games": games,
            "q": term or "",
            "total": total,
            "page": current_page,
            "total_pages": total_pages,
            "page_numbers": _page_numbers(current_page, total_pages),
        },
    )


@router.get("/jogos/novo", response_class=HTMLResponse)
def game_new_form(request: Request, admin: CurrentAdmin, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(
        request, "admin/game_form.html", _game_form_context(db, admin=admin, game=None)
    )


@router.post("/jogos/novo", response_class=HTMLResponse)
def game_create(
    request: Request,
    admin: CurrentAdmin,
    title: str = Form(...),
    slug: str = Form(""),
    genre: str = Form(""),
    developer: str = Form(""),
    publisher: str = Form(""),
    cover_url: str = Form(""),
    cover_file: UploadFile | None = File(None),
    release_date: str = Form(""),
    description: str = Form(""),
    platform_ids: list[int] = Form(default=[]),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    if not title.strip():
        return templates.TemplateResponse(
            request,
            "admin/game_form.html",
            _game_form_context(
                db,
                admin=admin,
                game=None,
                error="O título é obrigatório.",
                form={
                    "title": title,
                    "slug": slug,
                    "genre": genre,
                    "developer": developer,
                    "publisher": publisher,
                    "cover_url": cover_url,
                    "release_date": release_date,
                    "description": description,
                    "platform_ids": platform_ids,
                },
            ),
            status_code=400,
        )

    try:
        uploaded_cover = _save_game_cover(cover_file)
    except ValueError as error:
        return templates.TemplateResponse(
            request,
            "admin/game_form.html",
            _game_form_context(
                db,
                admin=admin,
                game=None,
                error=str(error),
                form={
                    "title": title,
                    "slug": slug,
                    "genre": genre,
                    "developer": developer,
                    "publisher": publisher,
                    "cover_url": cover_url,
                    "release_date": release_date,
                    "description": description,
                    "platform_ids": platform_ids,
                },
            ),
            status_code=400,
        )

    game = Game(
        title=title.strip(),
        slug=_unique_slug(db, slug or title),
        genre=_clean(genre),
        developer=_clean(developer),
        publisher=_clean(publisher),
        cover_url=uploaded_cover or _clean(cover_url),
        release_date=_parse_date(release_date),
        description=_clean(description),
    )
    db.add(game)
    db.flush()
    _sync_platforms(db, game, platform_ids)
    db.commit()
    return _redirect(GAMES_URL, flash="Jogo cadastrado com sucesso.")


@router.get("/jogos/{game_id}/editar", response_class=HTMLResponse)
def game_edit_form(
    game_id: int,
    request: Request,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    game = db.get(Game, game_id)
    if game is None:
        return RedirectResponse(url=GAMES_URL, status_code=303)
    return templates.TemplateResponse(
        request, "admin/game_form.html", _game_form_context(db, admin=admin, game=game)
    )


@router.post("/jogos/{game_id}/editar", response_class=HTMLResponse)
def game_update(
    game_id: int,
    request: Request,
    admin: CurrentAdmin,
    title: str = Form(...),
    slug: str = Form(""),
    genre: str = Form(""),
    developer: str = Form(""),
    publisher: str = Form(""),
    cover_url: str = Form(""),
    cover_file: UploadFile | None = File(None),
    release_date: str = Form(""),
    description: str = Form(""),
    platform_ids: list[int] = Form(default=[]),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    game = db.get(Game, game_id)
    if game is None:
        return RedirectResponse(url=GAMES_URL, status_code=303)

    if not title.strip():
        return templates.TemplateResponse(
            request,
            "admin/game_form.html",
            _game_form_context(
                db,
                admin=admin,
                game=game,
                error="O título é obrigatório.",
                form={
                    "title": title,
                    "slug": slug,
                    "genre": genre,
                    "developer": developer,
                    "publisher": publisher,
                    "cover_url": cover_url,
                    "release_date": release_date,
                    "description": description,
                    "platform_ids": platform_ids,
                },
            ),
            status_code=400,
        )

    try:
        uploaded_cover = _save_game_cover(cover_file)
    except ValueError as error:
        return templates.TemplateResponse(
            request,
            "admin/game_form.html",
            _game_form_context(
                db,
                admin=admin,
                game=game,
                error=str(error),
                form={
                    "title": title,
                    "slug": slug,
                    "genre": genre,
                    "developer": developer,
                    "publisher": publisher,
                    "cover_url": cover_url,
                    "release_date": release_date,
                    "description": description,
                    "platform_ids": platform_ids,
                },
            ),
            status_code=400,
        )

    previous_cover = game.cover_url
    game.title = title.strip()
    game.slug = _unique_slug(db, slug or title, exclude_id=game.id)
    game.genre = _clean(genre)
    game.developer = _clean(developer)
    game.publisher = _clean(publisher)
    game.cover_url = uploaded_cover or _clean(cover_url)
    game.release_date = _parse_date(release_date)
    game.description = _clean(description)
    _sync_platforms(db, game, platform_ids)
    db.commit()
    # Capa trocada ou removida: apaga o arquivo antigo, se ele ficou orfao.
    if game.cover_url != previous_cover:
        _remove_game_cover(db, previous_cover, exclude_game_id=game.id)
    return _redirect(GAMES_URL, flash="Alterações do jogo salvas com sucesso.")


@router.post("/jogos/{game_id}/excluir")
def game_delete(
    game_id: int,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    game = db.get(Game, game_id)
    if game is not None:
        cover_url = game.cover_url
        db.delete(game)
        db.commit()
        # Remove a capa enviada junto com o jogo, se ela nao for usada por outro.
        _remove_game_cover(db, cover_url)
        return _redirect(GAMES_URL, flash="Jogo excluído.")
    return _redirect(GAMES_URL, flash="Jogo não encontrado.", level="error")


# ---------------------------------------------------------------------------
# Catalogo: ofertas de afiliado
# ---------------------------------------------------------------------------


@router.post("/jogos/{game_id}/ofertas")
def offer_create(
    game_id: int,
    admin: CurrentAdmin,
    store: str = Form(...),
    url: str = Form(...),
    price: str = Form(""),
    currency: str = Form("BRL"),
    platform_id: str = Form(""),
    edition: str = Form(""),
    position: str = Form("0"),
    is_active: str | None = Form(None),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    game = db.get(Game, game_id)
    if game is None:
        return RedirectResponse(url=GAMES_URL, status_code=303)

    store, url = store.strip(), url.strip()
    if store and url:
        db.add(
            GameOffer(
                game_id=game.id,
                store=store,
                url=url,
                price_cents=_parse_price(price),
                currency=_clean_currency(currency),
                platform_id=_parse_int(platform_id),
                edition=_clean(edition),
                position=_parse_int(position) or 0,
                is_active=is_active == "on",
            )
        )
        db.commit()
        return _redirect(f"{GAMES_URL}/{game.id}/editar", flash="Oferta adicionada.")
    return _redirect(
        f"{GAMES_URL}/{game.id}/editar",
        flash="Informe a loja e a URL de afiliado da oferta.",
        level="error",
    )


@router.post("/ofertas/{offer_id}/editar")
def offer_update(
    offer_id: int,
    admin: CurrentAdmin,
    store: str = Form(...),
    url: str = Form(...),
    price: str = Form(""),
    currency: str = Form("BRL"),
    platform_id: str = Form(""),
    edition: str = Form(""),
    position: str = Form("0"),
    is_active: str | None = Form(None),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    offer = db.get(GameOffer, offer_id)
    if offer is None:
        return RedirectResponse(url=GAMES_URL, status_code=303)

    offer.store = store.strip() or offer.store
    offer.url = url.strip() or offer.url
    offer.price_cents = _parse_price(price)
    offer.currency = _clean_currency(currency)
    offer.platform_id = _parse_int(platform_id)
    offer.edition = _clean(edition)
    offer.position = _parse_int(position) or 0
    offer.is_active = is_active == "on"
    db.commit()
    return _redirect(f"{GAMES_URL}/{offer.game_id}/editar", flash="Oferta atualizada.")


@router.post("/ofertas/{offer_id}/excluir")
def offer_delete(
    offer_id: int,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    offer = db.get(GameOffer, offer_id)
    if offer is None:
        return RedirectResponse(url=GAMES_URL, status_code=303)
    game_id = offer.game_id
    db.delete(offer)
    db.commit()
    return _redirect(f"{GAMES_URL}/{game_id}/editar", flash="Oferta removida.")


# ---------------------------------------------------------------------------
# Catalogo: plataformas
# ---------------------------------------------------------------------------


@router.get("/plataformas", response_class=HTMLResponse)
def platforms_page(request: Request, admin: CurrentAdmin, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "admin/platforms.html",
        {"admin": admin, "active": "platforms", "platforms": _all_platforms(db), "error": None},
    )


@router.post("/plataformas", response_class=HTMLResponse)
def platform_create(
    request: Request,
    admin: CurrentAdmin,
    name: str = Form(...),
    manufacturer: str = Form(""),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    name = name.strip()
    if not name:
        return templates.TemplateResponse(
            request,
            "admin/platforms.html",
            {
                "admin": admin,
                "active": "platforms",
                "platforms": _all_platforms(db),
                "error": "O nome da plataforma é obrigatório.",
            },
            status_code=400,
        )

    if db.scalar(select(Platform.id).where(func.lower(Platform.name) == name.lower())) is not None:
        return templates.TemplateResponse(
            request,
            "admin/platforms.html",
            {
                "admin": admin,
                "active": "platforms",
                "platforms": _all_platforms(db),
                "error": "Já existe uma plataforma com esse nome.",
            },
            status_code=409,
        )

    db.add(Platform(name=name, manufacturer=_clean(manufacturer)))
    db.commit()
    return _redirect(PLATFORMS_URL, flash="Plataforma cadastrada com sucesso.")


@router.post("/plataformas/{platform_id}/excluir")
def platform_delete(
    platform_id: int,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    platform = db.get(Platform, platform_id)
    if platform is not None:
        db.delete(platform)
        db.commit()
        return _redirect(PLATFORMS_URL, flash="Plataforma excluída.")
    return _redirect(PLATFORMS_URL, flash="Plataforma não encontrada.", level="error")


# ---------------------------------------------------------------------------
# Catalogo: generos
# ---------------------------------------------------------------------------


@router.get("/generos", response_class=HTMLResponse)
def genres_page(request: Request, admin: CurrentAdmin, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "admin/genres.html",
        {"admin": admin, "active": "genres", "genres": _all_genres(db), "error": None},
    )


@router.post("/generos", response_class=HTMLResponse)
def genre_create(
    request: Request,
    admin: CurrentAdmin,
    name: str = Form(...),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    name = name.strip()
    if not name:
        return templates.TemplateResponse(
            request,
            "admin/genres.html",
            {
                "admin": admin,
                "active": "genres",
                "genres": _all_genres(db),
                "error": "O nome do gênero é obrigatório.",
            },
            status_code=400,
        )

    if db.scalar(select(Genre.id).where(func.lower(Genre.name) == name.lower())) is not None:
        return templates.TemplateResponse(
            request,
            "admin/genres.html",
            {
                "admin": admin,
                "active": "genres",
                "genres": _all_genres(db),
                "error": "Já existe um gênero com esse nome.",
            },
            status_code=409,
        )

    db.add(Genre(name=name))
    db.commit()
    return _redirect(GENRES_URL, flash="Gênero cadastrado com sucesso.")


@router.post("/generos/{genre_id}/excluir")
def genre_delete(
    genre_id: int,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    genre = db.get(Genre, genre_id)
    if genre is not None:
        db.delete(genre)
        db.commit()
        return _redirect(GENRES_URL, flash="Gênero excluído.")
    return _redirect(GENRES_URL, flash="Gênero não encontrado.", level="error")


# ---------------------------------------------------------------------------
# Catalogo: edicoes
# ---------------------------------------------------------------------------


@router.get("/edicoes", response_class=HTMLResponse)
def editions_page(request: Request, admin: CurrentAdmin, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "admin/editions.html",
        {"admin": admin, "active": "editions", "editions": _all_editions(db), "error": None},
    )


@router.post("/edicoes", response_class=HTMLResponse)
def edition_create(
    request: Request,
    admin: CurrentAdmin,
    name: str = Form(...),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    name = name.strip()
    if not name:
        return templates.TemplateResponse(
            request,
            "admin/editions.html",
            {
                "admin": admin,
                "active": "editions",
                "editions": _all_editions(db),
                "error": "O nome da edição é obrigatório.",
            },
            status_code=400,
        )

    if db.scalar(select(Edition.id).where(func.lower(Edition.name) == name.lower())) is not None:
        return templates.TemplateResponse(
            request,
            "admin/editions.html",
            {
                "admin": admin,
                "active": "editions",
                "editions": _all_editions(db),
                "error": "Já existe uma edição com esse nome.",
            },
            status_code=409,
        )

    db.add(Edition(name=name))
    db.commit()
    return _redirect(EDITIONS_URL, flash="Edição cadastrada com sucesso.")


@router.post("/edicoes/{edition_id}/excluir")
def edition_delete(
    edition_id: int,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    edition = db.get(Edition, edition_id)
    if edition is not None:
        db.delete(edition)
        db.commit()
        return _redirect(EDITIONS_URL, flash="Edição excluída.")
    return _redirect(EDITIONS_URL, flash="Edição não encontrada.", level="error")


# ---------------------------------------------------------------------------
# Guias e etapas
# ---------------------------------------------------------------------------


@router.get("/guias", response_class=HTMLResponse)
def guides_page(
    request: Request,
    admin: CurrentAdmin,
    q: str = "",
    guide_status: str = "",
    db: Session = Depends(get_db),
) -> HTMLResponse:
    term = _clean(q)
    status_value = _clean(guide_status)
    stmt = select(Guide).join(Game)
    if term:
        like = f"%{term.lower()}%"
        stmt = stmt.where(
            func.lower(Guide.title).like(like) | func.lower(Game.title).like(like)
        )
    if status_value:
        try:
            stmt = stmt.where(Guide.status == GuideStatus(status_value))
        except ValueError:
            status_value = None
    guides = db.scalars(stmt.order_by(Guide.updated_at.desc(), Guide.id.desc()).limit(200)).all()
    return templates.TemplateResponse(
        request,
        "admin/guides.html",
        {
            "admin": admin,
            "active": "guides",
            "guides": guides,
            "q": term or "",
            "selected_status": status_value or "",
            "guide_statuses": list(GuideStatus),
        },
    )


@router.get("/guias/novo", response_class=HTMLResponse)
def guide_new_form(
    request: Request,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "admin/guide_form.html",
        _guide_form_context(db, admin=admin, guide=None),
    )


@router.post("/guias/novo", response_class=HTMLResponse)
def guide_create(
    request: Request,
    admin: CurrentAdmin,
    game_id: int = Form(...),
    title: str = Form(...),
    slug: str = Form(""),
    guide_type: str = Form("walkthrough"),
    summary: str = Form(""),
    spoiler_level: str = Form("none"),
    guide_status: str = Form("draft"),
    source: str = Form(""),
    license: str = Form(""),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    form = {
        "game_id": str(game_id),
        "title": title,
        "slug": slug,
        "type": guide_type,
        "summary": summary,
        "spoiler_level": spoiler_level,
        "status": guide_status,
        "source": source,
        "license": license,
    }
    game = db.get(Game, game_id)
    try:
        parsed_type = GuideType(guide_type)
        parsed_spoilers = SpoilerLevel(spoiler_level)
        parsed_status = GuideStatus(guide_status)
    except ValueError:
        parsed_type, parsed_spoilers, parsed_status = (
            GuideType.WALKTHROUGH,
            SpoilerLevel.NONE,
            GuideStatus.DRAFT,
        )
        error = "Selecione valores válidos para tipo, spoilers e status."
    else:
        error = None

    if game is None:
        error = "Selecione um jogo do catálogo."
    elif not title.strip():
        error = "O título é obrigatório."

    if error:
        return templates.TemplateResponse(
            request,
            "admin/guide_form.html",
            _guide_form_context(db, admin=admin, guide=None, error=error, form=form),
            status_code=400,
        )

    guide = Guide(
        game_id=game_id,
        author_id=admin.id,
        title=title.strip(),
        slug=_unique_guide_slug(db, slug or title),
        type=parsed_type,
        summary=_clean(summary),
        spoiler_level=parsed_spoilers,
        status=parsed_status,
        source=_clean(source),
        license=_clean(license),
    )
    db.add(guide)
    db.commit()
    return _redirect(f"/admin/guias/{guide.id}/editar", flash="Guia criado com sucesso.")


@router.get("/guias/{guide_id}/editar", response_class=HTMLResponse)
def guide_edit_form(
    guide_id: int,
    request: Request,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    guide = db.get(Guide, guide_id)
    if guide is None:
        return RedirectResponse(url="/admin/guias", status_code=303)
    return templates.TemplateResponse(
        request,
        "admin/guide_form.html",
        _guide_form_context(db, admin=admin, guide=guide),
    )


@router.post("/guias/{guide_id}/editar", response_class=HTMLResponse)
def guide_update(
    guide_id: int,
    request: Request,
    admin: CurrentAdmin,
    game_id: int = Form(...),
    title: str = Form(...),
    slug: str = Form(""),
    guide_type: str = Form("walkthrough"),
    summary: str = Form(""),
    spoiler_level: str = Form("none"),
    guide_status: str = Form("draft"),
    source: str = Form(""),
    license: str = Form(""),
    db: Session = Depends(get_db),
) -> Response:
    guide = db.get(Guide, guide_id)
    if guide is None:
        return RedirectResponse(url="/admin/guias", status_code=303)

    form = {
        "game_id": str(game_id),
        "title": title,
        "slug": slug,
        "type": guide_type,
        "summary": summary,
        "spoiler_level": spoiler_level,
        "status": guide_status,
        "source": source,
        "license": license,
    }
    game = db.get(Game, game_id)
    try:
        parsed_type = GuideType(guide_type)
        parsed_spoilers = SpoilerLevel(spoiler_level)
        parsed_status = GuideStatus(guide_status)
    except ValueError:
        parsed_type, parsed_spoilers, parsed_status = (
            GuideType.WALKTHROUGH,
            SpoilerLevel.NONE,
            GuideStatus.DRAFT,
        )
        error = "Selecione valores válidos para tipo, spoilers e status."
    else:
        error = None

    if game is None:
        error = "Selecione um jogo do catálogo."
    elif not title.strip():
        error = "O título é obrigatório."

    if error:
        return templates.TemplateResponse(
            request,
            "admin/guide_form.html",
            _guide_form_context(db, admin=admin, guide=guide, error=error, form=form),
            status_code=400,
        )

    guide.game_id = game_id
    guide.title = title.strip()
    guide.slug = _unique_guide_slug(db, slug or title, exclude_id=guide.id)
    guide.type = parsed_type
    guide.summary = _clean(summary)
    guide.spoiler_level = parsed_spoilers
    guide.status = parsed_status
    guide.source = _clean(source)
    guide.license = _clean(license)
    guide.author_id = admin.id
    db.commit()
    return _redirect(f"/admin/guias/{guide.id}/editar", flash="Guia atualizado com sucesso.")


@router.post("/guias/{guide_id}/excluir")
def guide_delete(
    guide_id: int,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    guide = db.get(Guide, guide_id)
    if guide is not None:
        db.delete(guide)
        db.commit()
        return _redirect("/admin/guias", flash="Guia excluído.")
    return _redirect("/admin/guias", flash="Guia não encontrado.", level="error")


@router.post("/guias/{guide_id}/secoes")
def guide_section_create(
    guide_id: int,
    admin: CurrentAdmin,
    title: str = Form(...),
    content: str = Form(...),
    position: str = Form(""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    guide = db.get(Guide, guide_id)
    if guide is None or not title.strip() or not content.strip():
        return _redirect(
            f"/admin/guias/{guide_id}/editar",
            flash="Informe o título e o conteúdo da seção.",
            level="error",
        )

    current_positions = db.scalars(
        select(GuideSection.position).where(GuideSection.guide_id == guide_id)
    ).all()
    section = GuideSection(
        guide_id=guide_id,
        title=title.strip(),
        position=max(current_positions, default=0) + 1,
        content=content.strip(),
    )
    db.add(section)
    db.flush()
    _reorder_guide_sections(
        db,
        guide_id,
        moved=section,
        requested_position=_parse_int(position),
    )
    db.commit()
    return _redirect(f"/admin/guias/{guide_id}/editar", flash="Seção adicionada.")


@router.post("/guias/{guide_id}/secoes/{section_id}/editar")
def guide_section_update(
    guide_id: int,
    section_id: int,
    admin: CurrentAdmin,
    title: str = Form(...),
    content: str = Form(...),
    position: str = Form(""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    section = db.get(GuideSection, section_id)
    if section is None or section.guide_id != guide_id:
        return _redirect(
            f"/admin/guias/{guide_id}/editar",
            flash="Seção não encontrada.",
            level="error",
        )
    if not title.strip() or not content.strip():
        return _redirect(
            f"/admin/guias/{guide_id}/editar",
            flash="Informe o título e o conteúdo da seção.",
            level="error",
        )

    section.title = title.strip()
    section.content = content.strip()
    _reorder_guide_sections(
        db,
        guide_id,
        moved=section,
        requested_position=_parse_int(position),
    )
    db.commit()
    return _redirect(f"/admin/guias/{guide_id}/editar", flash="Seção atualizada.")


@router.post("/guias/{guide_id}/secoes/{section_id}/excluir")
def guide_section_delete(
    guide_id: int,
    section_id: int,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    section = db.get(GuideSection, section_id)
    if section is not None and section.guide_id == guide_id:
        db.delete(section)
        db.flush()
        _reorder_guide_sections(db, guide_id)
        db.commit()
        return _redirect(f"/admin/guias/{guide_id}/editar", flash="Seção excluída.")
    return _redirect(f"/admin/guias/{guide_id}/editar", flash="Seção não encontrada.", level="error")


# ---------------------------------------------------------------------------
# Suporte: caixa de entrada (relatar bug / pedido de jogo)
# ---------------------------------------------------------------------------


@router.get("/suporte", response_class=HTMLResponse)
def support_page(
    request: Request,
    admin: CurrentAdmin,
    q: str = "",
    support_status: str = "",
    support_type: str = "",
    db: Session = Depends(get_db),
) -> HTMLResponse:
    term = _clean(q)
    status_value = _clean(support_status)
    type_value = _clean(support_type)

    stmt = select(SupportRequest).join(User)
    if term:
        like = f"%{term.lower()}%"
        stmt = stmt.where(
            func.lower(SupportRequest.subject).like(like)
            | func.lower(SupportRequest.message).like(like)
            | func.lower(User.name).like(like)
            | func.lower(User.email).like(like)
        )
    if status_value:
        try:
            stmt = stmt.where(SupportRequest.status == SupportRequestStatus(status_value))
        except ValueError:
            status_value = None
    if type_value:
        try:
            stmt = stmt.where(SupportRequest.type == SupportRequestType(type_value))
        except ValueError:
            type_value = None

    requests_list = db.scalars(
        stmt.order_by(SupportRequest.created_at.desc(), SupportRequest.id.desc()).limit(200)
    ).all()
    return templates.TemplateResponse(
        request,
        "admin/support.html",
        {
            "admin": admin,
            "active": "support",
            "requests": requests_list,
            "q": term or "",
            "support_statuses": list(SupportRequestStatus),
            "support_types": list(SupportRequestType),
            "selected_status": status_value or "",
            "selected_type": type_value or "",
        },
    )


@router.get("/suporte/{request_id}", response_class=HTMLResponse)
def support_detail(
    request_id: int,
    request: Request,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> HTMLResponse:
    item = db.get(SupportRequest, request_id)
    if item is None:
        return _redirect(SUPPORT_URL, flash="Chamado não encontrado.", level="error")
    return templates.TemplateResponse(
        request,
        "admin/support_detail.html",
        {
            "admin": admin,
            "active": "support",
            "item": item,
            "support_statuses": list(SupportRequestStatus),
        },
    )


@router.post("/suporte/{request_id}")
def support_update(
    request_id: int,
    admin: CurrentAdmin,
    status: str = Form(...),
    admin_note: str = Form(""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    item = db.get(SupportRequest, request_id)
    if item is None:
        return _redirect(SUPPORT_URL, flash="Chamado não encontrado.", level="error")
    try:
        item.status = SupportRequestStatus(status)
    except ValueError:
        return _redirect(f"{SUPPORT_URL}/{request_id}", flash="Status inválido.", level="error")
    item.admin_note = _clean(admin_note)
    db.commit()
    return _redirect(f"{SUPPORT_URL}/{request_id}", flash="Chamado atualizado.")
