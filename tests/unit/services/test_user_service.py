from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.schemas.user_schema import UserCreateRequest
from app.services.user_service import UserService

_SVC = "app.services.user_service"


def _create_request(**kw) -> UserCreateRequest:
    return UserCreateRequest(
        telegram_id=kw.get("telegram_id", 123456),
        telegram_username=kw.get("username", "testuser"),
        first_name=kw.get("first_name", "Test"),
        last_name=kw.get("last_name", "User"),
    )


class TestCreateUser:
    def _call(self, db=None, request=None, existing=None):
        db = db or MagicMock()
        request = request or _create_request()
        with (
            patch(f"{_SVC}.UserRepository.get_by_telegram_id", return_value=existing),
            patch(f"{_SVC}.UserRepository.create"),
            patch(f"{_SVC}.UserTradingConfigRepository.create"),
            patch(f"{_SVC}.UserMapper.to_model", return_value=MagicMock()),
            patch(f"{_SVC}.UserMapper.to_response", return_value=MagicMock()),
            patch(f"{_SVC}.UserTradingConfigMapper.to_default_model", return_value=MagicMock()),
        ):
            return UserService.create_user(db, request)

    def test_duplicate_telegram_id_raises_409(self):
        with pytest.raises(HTTPException) as exc:
            self._call(existing=MagicMock())
        assert exc.value.status_code == 409

    def test_new_user_returns_response(self):
        result = self._call(existing=None)
        assert result is not None

    def test_new_user_commits(self):
        db = MagicMock()
        self._call(db=db, existing=None)
        db.commit.assert_called_once()

    def test_new_user_refreshes(self):
        db = MagicMock()
        self._call(db=db, existing=None)
        db.refresh.assert_called_once()


class TestGetUser:
    def test_not_found_raises_404(self):
        db = MagicMock()
        with patch(f"{_SVC}.UserRepository.get_by_telegram_id", return_value=None):
            with pytest.raises(HTTPException) as exc:
                UserService.get_user_by_telegram_id(db, 999)
        assert exc.value.status_code == 404

    def test_found_returns_response(self):
        db = MagicMock()
        with (
            patch(f"{_SVC}.UserRepository.get_by_telegram_id", return_value=MagicMock()),
            patch(f"{_SVC}.UserMapper.to_response", return_value=MagicMock()),
        ):
            result = UserService.get_user_by_telegram_id(db, 123)
        assert result is not None


class TestDeleteUser:
    def test_not_found_raises_404(self):
        db = MagicMock()
        with patch(f"{_SVC}.UserRepository.get_by_telegram_id", return_value=None):
            with pytest.raises(HTTPException) as exc:
                UserService.delete_user(db, 999)
        assert exc.value.status_code == 404

    def test_found_deletes_and_commits(self):
        db = MagicMock()
        with (
            patch(f"{_SVC}.UserRepository.get_by_telegram_id", return_value=MagicMock()),
            patch(f"{_SVC}.UserRepository.delete"),
        ):
            UserService.delete_user(db, 123)
        db.commit.assert_called_once()
