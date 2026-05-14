from __future__ import annotations

import logging

from jwt import InvalidTokenError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from APP.CMS_BASICS.Login_resister.JwtUtil import JwtUtil
from APP.CMS_BASICS.Login_resister.UserRepository import UserRepository


logger = logging.getLogger(__name__)


class JwtAuthenticationFilter:
    def __init__(self, jwtUtil: JwtUtil | None = None) -> None:
        self.jwtUtil = jwtUtil or JwtUtil()

    def authenticate(self, token: str, session: Session):
        if not token:
            return None
        try:
            loginId = self.jwtUtil.extractLoginId(token)
            if not loginId:
                return None
            user = UserRepository(session).findByLoginId(loginId)
            if user is None:
                return None
            if not self.jwtUtil.isTokenValid(token, user.loginId):
                return None
            return user
        except InvalidTokenError:
            logger.warning("token_validation_failed")
            return None
        except SQLAlchemyError:
            logger.exception("token_user_lookup_failed")
            return None
        except Exception:
            logger.exception("token_authentication_failed")
            return None
