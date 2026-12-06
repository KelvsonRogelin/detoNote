"""Configuracoes centrais da aplicacao.

Todas as configuracoes vem de variaveis de ambiente (arquivo .env em dev).
Nenhum segredo deve ficar hardcoded fora dos valores de desenvolvimento.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/  (config.py esta em backend/app/core/config.py)
BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "DetoNOTE API"
    app_version: str = "0.1.0"
    debug: bool = True

    # Banco de dados: SQLite em desenvolvimento, PostgreSQL em producao.
    # A troca e feita apenas alterando DATABASE_URL - o codigo nao muda.
    database_url: str = f"sqlite:///{(BASE_DIR / 'gamehub.db').as_posix()}"

    # Autenticacao do app mobile (JWT)
    # Em desenvolvimento o padrao ja tem 32+ bytes (exigencia do HS256/RFC 7518).
    # Troque por um valor proprio antes de qualquer deploy.
    secret_key: str = "dev-only-jwt-secret-change-me-in-production-32bytes"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 dias

    # Sessao do backoffice web (cookie assinado)
    session_secret: str = "dev-only-session-secret-change-me-in-prod-32bytes"
    session_cookie_name: str = "gamehub_admin"

    # Chave privada da API SteamGridDB; nunca e enviada para o navegador.
    steamgriddb_api_key: str | None = None

    # Portal web (Jinja2 + HTMX)
    # Cookie proprio do jogador (separado do backoffice) - usado a partir do W4.
    player_session_cookie_name: str = "gamehub_player"
    # Link do botao "Baixar o app" na pagina /baixar.
    # Em producao aponte para a Google Play. Em testes aponta para o APK servido
    # pelo proprio backend (coloque o arquivo em app/static/downloads/).
    app_download_url: str = "/static/downloads/detonote.apk"

    # Redefinicao de senha: link enviado por e-mail com token de uso unico.
    public_web_url: str = "http://localhost:8000"
    password_reset_token_expire_minutes: int = 30
    password_reset_resend_seconds: int = 60
    # Atalho de desenvolvimento: quando ligado, o link de redefinicao tambem e
    # devolvido pela API e exibido na tela (portal/app), dispensando SMTP.
    # Deve permanecer desligado em producao - expoe que o e-mail esta cadastrado.
    password_reset_show_link: bool = False
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_starttls: bool = True
    smtp_use_ssl: bool = False

    # Origens liberadas para o app/backoffice (JSON ou "*")
    cors_origins: list[str] = ["*"]

    # Doacoes (LivePix): portal e app exibem o mesmo link.
    # O QR Code e gerado a partir de `donation_url` - nao ha imagem fixa.
    donation_url: str = "https://livepix.gg/detonote"
    # Widget de embed do LivePix, usado na pagina /doacoes do portal.
    donation_widget_url: str = (
        "https://widget.livepix.gg/embed/7de4a3ff-4691-4ed9-b111-d00081fb6313"
    )

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Retorna a instancia unica de Settings (cacheada)."""
    return Settings()


settings = get_settings()
