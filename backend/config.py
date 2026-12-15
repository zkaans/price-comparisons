from ipaddress import IPv4Address
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).with_name(".env"),
        env_file_encoding="utf8",
        hide_input_in_errors=True,
    )
    app_name: str = "Price Comparison API"
    app_env: Literal["development", "production"] = "development"
    repository_mode: Literal["mock", "mysql"] = "mock"
    jwt_secret_key: SecretStr = Field(min_length=32)
    access_token_expire_minutes: int = Field(60, ge=1, le=1440)
    tcp_host: str = "127.0.0.1"
    tcp_port: int = Field(9000, ge=0, le=65535)
    tcp_shared_secret: SecretStr = SecretStr("")
    enable_tcp_server: bool = True
    alert_worker_count: int = Field(2, ge=1, le=8)
    mock_password: SecretStr = SecretStr("")
    allowed_origins: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_settings(self):
        if not IPv4Address(self.tcp_host).is_loopback:
            raise ValueError("TCP must use an IPv4 loopback address")
        if self.repository_mode == "mock" and (
            self.app_env == "production" or len(self.mock_password) < 12
        ):
            raise ValueError(
                "Mock mode requires development and a local password of 12+ characters"
            )
        if self.enable_tcp_server and (
            len(self.tcp_shared_secret) < 32
            or self.tcp_shared_secret == self.jwt_secret_key
        ):
            raise ValueError("Provide a separate TCP secret of 32+ characters")
        for origin in self.allowed_origins:
            url = urlsplit(origin)
            if (
                url.scheme not in ("http", "https")
                or not url.hostname
                or "*" in origin
                or url.username
                or origin != f"{url.scheme}://{url.netloc}"
            ):
                raise ValueError("Use exact HTTP(S) origins without trailing slashes")
        return self
