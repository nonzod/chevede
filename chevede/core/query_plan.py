"""Piano dichiarativo: ammette filtri di catalogo, mai SQL o permessi."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PlanModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Constraint(PlanModel):
    fonte: Literal["visivo", "parlato", "catalogo", "parlato_o_catalogo"]
    testo: str = Field(min_length=1)


class Period(PlanModel):
    da: date | None = None
    a: date | None = None

    @model_validator(mode="after")
    def ordered(self) -> "Period":
        if self.da is not None and self.a is not None and self.da > self.a:
            raise ValueError("Il periodo deve avere estremi ordinati")
        if self.da is None and self.a is None:
            raise ValueError("Specificare almeno un estremo del periodo")
        return self


class Filters(PlanModel):
    archivio: int | None = Field(default=None, gt=0, strict=True)
    periodo: Period | None = None
    categoria: str | None = Field(default=None, min_length=1)
    luogo: str | None = Field(default=None, min_length=1)
    titolo: str | None = Field(default=None, min_length=1)


class QueryPlan(PlanModel):
    vincoli: list[Constraint] = Field(min_length=1)
    combinazione: Literal["tutti_nello_stesso_video", "almeno_uno"]
    granularita: Literal["scena", "video"]
    filtri: Filters
    limite: int = Field(gt=0, strict=True)
