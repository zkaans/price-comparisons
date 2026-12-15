"""Create a private development configuration once, without printing secrets."""

from pathlib import Path
from secrets import token_urlsafe

if __name__ == "__main__":
    template = Path(__file__).with_name(".env.example")
    content = template.read_text(encoding="utf8")
    for key in ("JWT_SECRET_KEY", "TCP_SHARED_SECRET", "MOCK_PASSWORD"):
        content = content.replace(key + "=\n", key + "=" + token_urlsafe(36) + "\n")
    with template.with_name(".env").open("x", encoding="utf8") as file:
        file.write(content)
    print("Created backend/.env. Open it locally for the mock password.")
