"""Schemas dos detonados/guias consumidos pelo app mobile.

Somente guias publicados sao expostos pela API; rascunhos, guias em revisao e
arquivados continuam restritos ao backoffice.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.models.enums import GuideType, SpoilerLevel


class GuideSectionRead(BaseModel):
    """Etapa/secao de um guia, na ordem de leitura definida por `position`."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    position: int
    content: str


class GuideSummaryRead(BaseModel):
    """Item da listagem: metadados do guia, sem o conteudo das secoes."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    slug: str
    type: GuideType
    summary: str | None = None
    spoiler_level: SpoilerLevel
    game_id: int
    game_title: str
    game_slug: str
    updated_at: datetime

    @computed_field
    @property
    def type_label(self) -> str:
        return self.type.label

    @computed_field
    @property
    def spoiler_label(self) -> str:
        return self.spoiler_level.label


class GuideRead(GuideSummaryRead):
    """Detalhe do guia, com as secoes para o leitor do app."""

    sections: list[GuideSectionRead] = Field(default_factory=list)
