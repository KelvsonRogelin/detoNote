"""Testes da conversao Markdown -> HTML segura dos guias/detonados."""

from app.core.markdown import render_markdown


def test_renders_basic_formatting() -> None:
    html = str(render_markdown("Texto **forte** e *enfatizado*."))

    assert "<strong>forte</strong>" in html
    assert "<em>enfatizado</em>" in html


def test_renders_headings_and_lists() -> None:
    html = str(render_markdown("## Título\n\n- um\n- dois\n\n1. primeiro"))

    assert "<h2>Título</h2>" in html
    assert "<ul>" in html
    assert html.count("<li>") == 3


def test_renders_links_and_code() -> None:
    html = str(render_markdown("[Site](https://exemplo.com) e `código`"))

    assert 'href="https://exemplo.com"' in html
    assert "<code>código</code>" in html


def test_escapes_raw_html() -> None:
    html = str(render_markdown("<script>alert(1)</script>"))

    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_blocks_dangerous_link_schemes() -> None:
    html = str(render_markdown("[clique](javascript:alert(1))"))

    assert "javascript:" not in html.lower()
    assert 'href="#"' in html


def test_empty_input_renders_nothing() -> None:
    assert str(render_markdown(None)) == ""
    assert str(render_markdown("")) == ""
