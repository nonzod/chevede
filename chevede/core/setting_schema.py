"""Validazione Pydantic dei valori delle impostazioni persistenti."""

from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    TypeAdapter,
    model_validator,
)


class SettingRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minimum: float | None = None
    maximum: float | None = None
    choices: list[Any] | None = None
    min_length: int | None = Field(default=None, ge=0)
    max_length: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def valid_bounds(self) -> "SettingRule":
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValueError("Il minimo non può superare il massimo")
        if (
            self.min_length is not None
            and self.max_length is not None
            and self.min_length > self.max_length
        ):
            raise ValueError("La lunghezza minima non può superare la massima")
        return self


ADAPTERS: dict[str, TypeAdapter[Any]] = {
    "boolean": TypeAdapter(StrictBool),
    "integer": TypeAdapter(StrictInt),
    "float": TypeAdapter(StrictFloat),
    "string": TypeAdapter(StrictStr),
    "list": TypeAdapter(list[Any]),
    "object": TypeAdapter(dict[str, Any]),
}


def validate_setting_value(kind: str, value: Any, rule_data: dict[str, Any]) -> Any:
    if kind not in ADAPTERS:
        raise ValueError(f"Tipo di impostazione sconosciuto: {kind}")
    parsed = ADAPTERS[kind].validate_python(value)
    rule = SettingRule.model_validate(rule_data)
    if rule.choices is not None and parsed not in rule.choices:
        raise ValueError("Valore non incluso nelle scelte consentite")
    if kind in {"integer", "float"}:
        if rule.minimum is not None and parsed < rule.minimum:
            raise ValueError("Valore inferiore al minimo")
        if rule.maximum is not None and parsed > rule.maximum:
            raise ValueError("Valore superiore al massimo")
    if kind in {"string", "list", "object"}:
        if rule.min_length is not None and len(parsed) < rule.min_length:
            raise ValueError("Valore più corto del minimo")
        if rule.max_length is not None and len(parsed) > rule.max_length:
            raise ValueError("Valore più lungo del massimo")
    return parsed
