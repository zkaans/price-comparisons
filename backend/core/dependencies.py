from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.schemas import User

from .errors import Problem


def service(name: str):
    def resolve(request: Request):
        return request.app.state.services[name]

    return Depends(resolve)


def get_current_user(
    request: Request,
    auth: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False)),
) -> User:
    if not auth:
        raise Problem(401, "Bearer token required")
    return request.app.state.services["auth"].identify(auth.credentials)[0]


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise Problem(403, "Administrator required")
    return user
