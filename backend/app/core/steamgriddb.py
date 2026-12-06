"""Cliente HTTP da API oficial da SteamGridDB."""

from __future__ import annotations

import time
from collections.abc import Callable
from threading import Lock
from urllib.parse import quote, urlsplit

import httpx

API_BASE_URL = "https://www.steamgriddb.com/api/v2"
API_HOST = "www.steamgriddb.com"
IMAGE_HOST = "steamgriddb.com"
REQUEST_TIMEOUT = httpx.Timeout(connect=5.0, read=20.0, write=10.0, pool=5.0)
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_RETRIES = 2
MAX_RETRY_DELAY_SECONDS = 5.0


class SteamGridDBError(RuntimeError):
    """Falha segura e sem dados de autenticacao da API externa."""


class SteamGridDBNotConfigured(SteamGridDBError):
    """A chave da API nao foi configurada."""


class SteamGridDBAuthenticationError(SteamGridDBError):
    """A chave da API foi recusada (HTTP 401/403)."""


class SteamGridDBNotFoundError(SteamGridDBError):
    """O recurso solicitado nao existe (HTTP 404)."""


class SteamGridDBRateLimitError(SteamGridDBError):
    """A API continuou limitando chamadas apos as tentativas controladas."""


class SteamGridDBUnavailableError(SteamGridDBError):
    """A API ou a rede falhou temporariamente."""


class SteamGridDBInvalidResponseError(SteamGridDBError):
    """A API retornou uma resposta fora do formato esperado."""


class SteamGridDBClient:
    """Cliente reutilizavel com Bearer Token somente nas chamadas da API."""

    def __init__(
        self,
        api_key: str | None,
        *,
        api_client: httpx.Client | None = None,
        image_client: httpx.Client | None = None,
        minimum_interval: float = 0.25,
        retries: int = MAX_RETRIES,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._api_key = api_key.strip() if api_key else ""
        self._api_client = api_client or httpx.Client(
            base_url=API_BASE_URL,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Accept": "application/json",
            },
            timeout=REQUEST_TIMEOUT,
            follow_redirects=False,
        )
        self._image_client = image_client or httpx.Client(
            timeout=REQUEST_TIMEOUT,
            follow_redirects=False,
        )
        self._owns_api_client = api_client is None
        self._owns_image_client = image_client is None
        self._minimum_interval = max(0.0, minimum_interval)
        self._retries = max(0, retries)
        self._sleep = sleep
        self._monotonic = monotonic
        self._last_request_at: float | None = None
        self._request_lock = Lock()

    def close(self) -> None:
        if self._owns_api_client:
            self._api_client.close()
        if self._owns_image_client:
            self._image_client.close()

    def __enter__(self) -> SteamGridDBClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _wait_for_slot(self) -> None:
        now = self._monotonic()
        if self._last_request_at is not None:
            delay = self._minimum_interval - (now - self._last_request_at)
            if delay > 0:
                self._sleep(delay)
        self._last_request_at = self._monotonic()

    @staticmethod
    def _retry_after(response: httpx.Response, attempt: int) -> float:
        value = response.headers.get("Retry-After", "")
        try:
            delay = float(value)
        except (TypeError, ValueError):
            delay = 0.5 * (2**attempt)
        return min(max(delay, 0.0), MAX_RETRY_DELAY_SECONDS)

    def _get_json(self, path: str, *, params: dict[str, str] | None = None) -> list[dict]:
        if not self._api_key:
            raise SteamGridDBNotConfigured(
                "Configure STEAMGRIDDB_API_KEY para usar a busca automática."
            )

        with self._request_lock:
            for attempt in range(self._retries + 1):
                self._wait_for_slot()
                try:
                    response = self._api_client.get(
                        f"{API_BASE_URL}{path}",
                        params=params,
                        headers={
                            "Authorization": f"Bearer {self._api_key}",
                            "Accept": "application/json",
                        },
                    )
                except (httpx.TimeoutException, httpx.NetworkError) as error:
                    if attempt >= self._retries:
                        raise SteamGridDBUnavailableError(
                            "A SteamGridDB não respondeu após novas tentativas."
                        ) from error
                    self._sleep(min(0.5 * (2**attempt), MAX_RETRY_DELAY_SECONDS))
                    continue

                status = response.status_code
                if status in (401, 403):
                    raise SteamGridDBAuthenticationError(
                        "A SteamGridDB recusou a chave configurada (HTTP "
                        f"{status})."
                    )
                if status == 404:
                    raise SteamGridDBNotFoundError("O recurso não foi encontrado na SteamGridDB.")
                if status == 429:
                    if attempt >= self._retries:
                        raise SteamGridDBRateLimitError(
                            "A SteamGridDB limitou as chamadas; tente novamente mais tarde."
                        )
                    self._sleep(self._retry_after(response, attempt))
                    continue
                if 500 <= status <= 599:
                    if attempt >= self._retries:
                        raise SteamGridDBUnavailableError(
                            f"A SteamGridDB está indisponível (HTTP {status})."
                        )
                    self._sleep(min(0.5 * (2**attempt), MAX_RETRY_DELAY_SECONDS))
                    continue
                if status < 200 or status >= 300:
                    raise SteamGridDBError(
                        f"A SteamGridDB retornou um erro HTTP {status}."
                    )

                try:
                    payload = response.json()
                except ValueError as error:
                    raise SteamGridDBInvalidResponseError(
                        "A SteamGridDB retornou uma resposta inválida."
                    ) from error
                if not isinstance(payload, dict) or payload.get("success") is False:
                    raise SteamGridDBInvalidResponseError(
                        "A SteamGridDB retornou uma resposta inválida."
                    )
                data = payload.get("data", [])
                if data is None:
                    return []
                if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
                    raise SteamGridDBInvalidResponseError(
                        "A SteamGridDB retornou dados fora do formato esperado."
                    )
                return data

        raise SteamGridDBUnavailableError("Não foi possível consultar a SteamGridDB.")

    def search_games(self, title: str) -> list[dict]:
        encoded_title = quote(title.strip(), safe="")
        if not encoded_title:
            return []
        return self._get_json(f"/search/autocomplete/{encoded_title}")

    def get_grids(
        self,
        game_id: int,
        *,
        dimensions: str | None = "600x900",
    ) -> list[dict]:
        if game_id <= 0:
            raise ValueError("O identificador do jogo SteamGridDB deve ser positivo.")
        return self._get_json(
            f"/grids/game/{game_id}",
            params={"dimensions": dimensions} if dimensions else None,
        )

    def download_image(self, url: str, *, max_bytes: int = MAX_IMAGE_BYTES) -> bytes:
        try:
            parts = urlsplit(url)
        except ValueError as error:
            raise SteamGridDBError("A URL da capa retornada pela SteamGridDB é inválida.") from error
        host = (parts.hostname or "").lower()
        if (
            parts.scheme != "https"
            or not host
            or not (host == IMAGE_HOST or host.endswith(f".{IMAGE_HOST}"))
            or parts.username is not None
            or parts.password is not None
        ):
            raise SteamGridDBError("A URL da capa retornada pela SteamGridDB é inválida.")

        for attempt in range(self._retries + 1):
            with self._request_lock:
                self._wait_for_slot()
                try:
                    with self._image_client.stream("GET", url) as response:
                        status = response.status_code
                        if status in (401, 403):
                            raise SteamGridDBAuthenticationError(
                                "O CDN da SteamGridDB recusou o acesso à imagem."
                            )
                        if status == 404:
                            raise SteamGridDBNotFoundError(
                                "A imagem selecionada não está mais disponível."
                            )
                        if status == 429 or 500 <= status <= 599:
                            if attempt >= self._retries:
                                if status == 429:
                                    raise SteamGridDBRateLimitError(
                                        "O CDN da SteamGridDB limitou o download da imagem."
                                    )
                                raise SteamGridDBUnavailableError(
                                    "O CDN da SteamGridDB está temporariamente indisponível."
                                )
                            self._sleep(
                                self._retry_after(response, attempt)
                                if status == 429
                                else min(0.5 * (2**attempt), MAX_RETRY_DELAY_SECONDS)
                            )
                            continue
                        if status < 200 or status >= 300:
                            raise SteamGridDBError(
                                f"O CDN da SteamGridDB retornou HTTP {status}."
                            )

                        content_length = response.headers.get("Content-Length")
                        if content_length:
                            try:
                                declared_size = int(content_length)
                            except ValueError as error:
                                raise SteamGridDBError(
                                    "O CDN retornou um tamanho de imagem inválido."
                                ) from error
                            if declared_size > max_bytes:
                                raise SteamGridDBError("A imagem excede o limite de 5 MB.")
                        chunks: list[bytes] = []
                        total = 0
                        for chunk in response.iter_bytes():
                            total += len(chunk)
                            if total > max_bytes:
                                raise SteamGridDBError("A imagem excede o limite de 5 MB.")
                            chunks.append(chunk)
                        return b"".join(chunks)
                except (httpx.TimeoutException, httpx.NetworkError) as error:
                    if attempt >= self._retries:
                        raise SteamGridDBUnavailableError(
                            "Falha temporária ao baixar a imagem da SteamGridDB."
                        ) from error
                    self._sleep(min(0.5 * (2**attempt), MAX_RETRY_DELAY_SECONDS))

        raise SteamGridDBUnavailableError("Não foi possível baixar a imagem.")
