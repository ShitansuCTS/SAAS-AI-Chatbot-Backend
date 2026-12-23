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
from typing import Literal


class WidgetSettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary_color: str | None = Field(
        default=None,
        pattern=r"^#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$",
    )
    position: Literal["left", "right"] | None = None
    header_title: str | None = Field(default=None, min_length=1, max_length=100)
    welcome_message: str | None = Field(
        default=None,
        min_length=1,
        max_length=500,
    )
    starter_questions: list[str] | None = Field(
        default=None,
        min_length=2,
        max_length=2,
    )
    input_placeholder: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
    )
    show_disclaimer: bool | None = None
    show_powered_by: bool | None = None

    @field_validator(
        "header_title",
        "welcome_message",
        "input_placeholder",
    )
    @classmethod
    def require_nonblank_widget_text(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Widget text settings cannot be null.")
        value = value.strip()
        if not value:
            raise ValueError("Widget text settings must not be blank.")
        return value

    @field_validator("starter_questions")
    @classmethod
    def validate_starter_questions(
        cls,
        value: list[str] | None,
    ) -> list[str] | None:
        if value is None:
            raise ValueError("Starter questions cannot be null.")
        questions = [question.strip() for question in value]
        if any(not question for question in questions):
            raise ValueError("Starter questions must not be blank.")
        if any(len(question) > 120 for question in questions):
            raise ValueError("Starter questions must be 120 characters or fewer.")
        return questions

    @model_validator(mode="after")
    def require_widget_setting(self):
        if not self.model_fields_set:
            raise ValueError("At least one widget setting must be provided.")
        return self


class CompanySettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_name: str | None = Field(default=None, min_length=1, max_length=200)
    logo_url: AnyHttpUrl | None = None
    agent_name: str | None = Field(default=None, min_length=1, max_length=80)
    system_prompt: str | None = Field(default=None, max_length=12000)
    fallback_message: str | None = Field(default=None, min_length=1, max_length=2000)
    support_email: str | None = Field(default=None, max_length=254)
    support_phone: str | None = Field(default=None, max_length=50)
    widget: WidgetSettingsPatch | None = None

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

    @field_validator("widget")
    @classmethod
    def require_widget_object(
        cls,
        value: WidgetSettingsPatch | None,
    ) -> WidgetSettingsPatch | None:
        if value is None:
            raise ValueError("Widget settings must be an object.")
        return value


class CompanyConfigurationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    settings: CompanySettingsPatch

    @model_validator(mode="after")
    def require_at_least_one_setting(self):
        if not self.settings.model_fields_set:
            raise ValueError("At least one company setting must be provided.")
        return self


class WidgetSettingsResponse(BaseModel):
    primary_color: str
    position: Literal["left", "right"]
    header_title: str
    welcome_message: str
    starter_questions: list[str] = Field(
        default_factory=lambda: [
            "What services do you offer?",
            "How can I contact your team?",
        ]
    )
    input_placeholder: str
    show_disclaimer: bool
    show_powered_by: bool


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
    widget: WidgetSettingsResponse


class CompanyConfigurationResponse(BaseModel):
    settings: CompanySettingsResponse
    updated_at: datetime


class PublicWidgetSettingsResponse(WidgetSettingsResponse):
    logo_url: AnyHttpUrl | None = None
    agent_name: str = "Nova"


class PublicWidgetConfigurationResponse(BaseModel):
    widget: PublicWidgetSettingsResponse
