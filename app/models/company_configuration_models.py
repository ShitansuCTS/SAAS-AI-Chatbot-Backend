import re
from datetime import datetime

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class CompanySettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_name: str | None = Field(default=None, min_length=1, max_length=200)
    logo_url: AnyHttpUrl | None = None
    agent_name: str | None = Field(default=None, min_length=1, max_length=80)
    system_prompt: str | None = Field(default=None, max_length=12000)
    fallback_message: str | None = Field(default=None, min_length=1, max_length=2000)
    support_email: str | None = Field(default=None, max_length=254)
    support_phone: str | None = Field(default=None, max_length=50)

    @field_validator("company_name")
    @classmethod
    def require_nonblank_company_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Company name cannot be null.")
        value = value.strip()
        if not value:
            raise ValueError("Company name must not be blank.")
        return value

    @field_validator("agent_name")
    @classmethod
    def require_nonblank_agent_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Agent name cannot be null.")
        value = value.strip()
        if not value:
            raise ValueError("Agent name must not be blank.")
        return value

    @field_validator("system_prompt")
    @classmethod
    def validate_system_prompt(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("System prompt cannot be null.")
        return value.strip()

    @field_validator("fallback_message")
    @classmethod
    def require_nonblank_fallback_message(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            raise ValueError("Fallback message cannot be null.")
        value = value.strip()
        if not value:
            raise ValueError("Fallback message must not be blank.")
        return value

    @field_validator("support_email")
    @classmethod
    def validate_support_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            return None
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Support email must be a valid email address.")
        return value

    @field_validator("support_phone")
    @classmethod
    def normalize_support_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class CompanyConfigurationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    settings: CompanySettingsPatch

    @model_validator(mode="after")
    def require_at_least_one_setting(self):
        if not self.settings.model_fields_set:
            raise ValueError("At least one company setting must be provided.")
        return self


class CompanySettingsResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    company_name: str
    logo_url: AnyHttpUrl | None = None
    agent_name: str = "Nova"
    system_prompt: str = ""
    fallback_message: str = (
        "I'm sorry, I couldn't find that information in our verified sources."
    )
    support_email: str | None = None
    support_phone: str | None = None


class CompanyConfigurationResponse(BaseModel):
    settings: CompanySettingsResponse
    updated_at: datetime
