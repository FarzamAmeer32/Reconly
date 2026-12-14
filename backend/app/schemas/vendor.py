"""Request and response shapes for vendors."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class VendorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    vendor_code: str = Field(min_length=1, max_length=80)
    email: EmailStr | None = None

    @field_validator("name", "vendor_code")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value


class VendorUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    vendor_code: str | None = Field(default=None, min_length=1, max_length=80)
    email: EmailStr | None = None

    @field_validator("name", "vendor_code", mode="before")
    @classmethod
    def validate_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("This field cannot be null.")
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @model_validator(mode="after")
    def require_a_change(self) -> "VendorUpdate":
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        return self


class VendorRead(BaseModel):
    id: int
    name: str
    vendor_code: str
    email: EmailStr | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
