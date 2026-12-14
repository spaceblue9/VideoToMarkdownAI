"""Secrets via Windows Credential Manager (keyring). Never store keys in config/DB/logs."""
from __future__ import annotations

import contextlib

import keyring

SERVICE = "VideoToMarkdownAI"


def _user(provider_id: str) -> str:
    return f"provider:{provider_id}"


def set_api_key(provider_id: str, api_key: str) -> None:
    keyring.set_password(SERVICE, _user(provider_id), api_key)


def get_api_key(provider_id: str) -> str:
    val = keyring.get_password(SERVICE, _user(provider_id))
    return val or ""


def delete_api_key(provider_id: str) -> None:
    with contextlib.suppress(keyring.errors.PasswordDeleteError):
        keyring.delete_password(SERVICE, _user(provider_id))


def has_api_key(provider_id: str) -> bool:
    return bool(get_api_key(provider_id))
