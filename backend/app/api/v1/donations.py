"""Configuracao publica de doacoes (LivePix).

O destino fica no servidor para que o portal e o app usem sempre o mesmo link:
mudar `DONATION_URL` no .env reflete nos dois sem precisar de novo build do app.
"""

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["Doações"])


@router.get("/donations", summary="Link de doacao do LivePix")
def donations() -> dict[str, str]:
    """Devolve o link de doacao e o widget usado no portal.

    O app monta o QR Code no aparelho a partir de `url`.
    """
    return {
        "url": settings.donation_url,
        "widget_url": settings.donation_widget_url,
    }
