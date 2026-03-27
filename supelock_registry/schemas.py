"""
Request and response schemas for the registry API.
"""

from pydantic import BaseModel, field_validator
from typing import Optional
import base64


class RegisterRequest(BaseModel):
    actor_id: str
    public_key: str          # Base64-encoded Ed25519 public key (32 bytes → 44 chars)
    label: Optional[str] = None   # Human-readable name e.g. "ci-pipeline-bot"
    owner: Optional[str] = None   # Optional owner identifier

    @field_validator("actor_id")
    @classmethod
    def actor_id_valid(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("actor_id must not be empty")
        if len(v) > 128:
            raise ValueError("actor_id must be 128 chars or fewer")
        allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")
        if not all(c in allowed for c in v):
            raise ValueError("actor_id may only contain alphanumerics, hyphens, underscores, dots")
        return v

    @field_validator("public_key")
    @classmethod
    def public_key_valid(cls, v: str) -> str:
        v = v.strip()
        try:
            raw = base64.b64decode(v)
        except Exception:
            raise ValueError("public_key must be valid base64")
        if len(raw) != 32:
            raise ValueError("public_key must be a 32-byte Ed25519 public key")
        return v


class ActorResponse(BaseModel):
    actor_id: str
    public_key: str
    created_at: str
    revoked: bool
    label: Optional[str]
    owner: Optional[str]


class RegisterResponse(BaseModel):
    actor_id: str
    public_key: str
    created_at: str
    message: str


class RevokeResponse(BaseModel):
    actor_id: str
    revoked: bool
    message: str


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None