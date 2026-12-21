from backend.core.errors import Problem
from backend.core.meta import BaseService, register_service
from backend.core.security import decode, hasher, sign
from backend.schemas import Credentials, ProfileUpdate, Register, Token, User


@register_service
class AuthService(BaseService):
    service_id = "auth"

    def register(self, data: Register) -> User:
        password = data.password.get_secret_value()
        if not password.strip():
            raise Problem(422, "Blank password")
        return User.model_validate(
            self.repo.create_user(data.email.lower(), hasher.hash(password))
        )

    def login(self, data: Credentials) -> Token:
        user = self.repo.get_user_by_email(data.email.lower())
        if not user or not hasher.verify(
            data.password.get_secret_value(), user["password_hash"]
        ):
            raise Problem(401, "Invalid credentials")
        return Token(access_token=sign(user["id"], self.settings))

    def identify(self, token: str) -> tuple[User, int]:
        uid, expiry = decode(token, self.settings)
        user = self.repo.get_user_by_id(uid)
        if not user:
            raise Problem(401, "Unknown account")
        return User.model_validate(user), expiry

    def update_profile(self, uid: int, data: ProfileUpdate) -> User:
        clean = data.full_name.strip()
        if not clean:
            raise Problem(422, "Blank full name")
        return User.model_validate(self.repo.update_user_profile(uid, clean))
