"""Renderizacao do conteudo editorial (guias/detonados) escrito em Markdown.

O texto vem do backoffice e e exibido no portal e no app. Como o conteudo e
público, a conversao para HTML precisa ser segura:

- o HTML cru escrito no editor e neutralizado (``&``, ``<`` e ``>`` viram
  entidades), de modo que apenas as tags geradas pelo proprio conversor
  chegam ao navegador;
- esquemas de URL perigosos (``javascript:``, ``data:``...) sao removidos de
  ``href``/``src``.

O resultado e devolvido como ``Markup`` para que o Jinja nao o escape de novo.
"""

import html
import re
from typing import Final

import markdown as markdown_lib
from markupsafe import Markup

# `extra` traz tabelas/cercas de codigo; `sane_lists` evita listas acidentais e
# `nl2br` preserva quebras de linha simples (comportamento dos guias antigos).
_EXTENSIONS: Final[tuple[str, ...]] = ("extra", "sane_lists", "nl2br")

# Alvos apenas em atributos de URL, para nao mexer em texto comum (ex.: "data:").
_UNSAFE_URL: Final[re.Pattern[str]] = re.compile(
    r'(?i)(href|src)(\s*=\s*["\'])\s*(?:javascript|vbscript|data)\s*:[^"\']*'
)


def render_markdown(text: str | None) -> Markup:
    """Converte Markdown em HTML seguro, pronto para exibir no portal."""
    if not text:
        return Markup("")

    # O editor escreve Markdown, nao HTML: neutraliza qualquer tag crua.
    escaped = html.escape(text, quote=False)
    rendered = markdown_lib.markdown(escaped, extensions=list(_EXTENSIONS))
    rendered = _UNSAFE_URL.sub(r"\1\2#", rendered)
    return Markup(rendered)
