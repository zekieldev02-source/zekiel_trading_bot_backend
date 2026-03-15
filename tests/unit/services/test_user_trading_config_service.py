from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.core.enums.trading_mode import TradingMode
from app.schemas.user_trading_config_schema import UserTradingConfigUpdateRequest
from app.services.reset_service import ResetService
from app.services.user_trading_config_service import UserTradingConfigService

_SVC_CONFIG = "app.services.user_trading_config_service"
_SVC_RESET = "app.services.reset_service"


class TestGetConfig:
    def test_user_not_found_raises_404(self):
        db = MagicMock()
        with patch(f"{_SVC_CONFIG}.UserRepository.get_by_telegram_id", return_value=None):
            with pytest.raises(HTTPException) as exc:
                UserTradingConfigService.get_config(db, 999)
        assert exc.value.status_code == 404

    def test_config_not_found_raises_404(self):
        db = MagicMock()
        with (
            patch(f"{_SVC_CONFIG}.UserRepository.get_by_telegram_id", return_value=MagicMock()),
            patch(
                f"{_SVC_CONFIG}.UserTradingConfigRepository.get_by_user_id",
                return_value=None,
            ),
        ):
            with pytest.raises(HTTPException) as exc:
                UserTradingConfigService.get_config(db, 123)
        assert exc.value.status_code == 404

    def test_success_returns_response(self):
        db = MagicMock()
        with (
            patch(f"{_SVC_CONFIG}.UserRepository.get_by_telegram_id", return_value=MagicMock()),
            patch(
                f"{_SVC_CONFIG}.UserTradingConfigRepository.get_by_user_id",
                return_value=MagicMock(),
            ),
            patch(
                f"{_SVC_CONFIG}.UserTradingConfigMapper.to_response",
                return_value=MagicMock(),
            ),
        ):
            result = UserTradingConfigService.get_config(db, 123)
        assert result is not None


class TestUpdateConfig:
    def _req(self, **kw) -> UserTradingConfigUpdateRequest:
        return UserTradingConfigUpdateRequest(**kw)

    def test_user_not_found_raises_404(self):
        db = MagicMock()
        with patch(f"{_SVC_CONFIG}.UserRepository.get_by_telegram_id", return_value=None):
            with pytest.raises(HTTPException) as exc:
                UserTradingConfigService.update_config(db, 999, self._req())
        assert exc.value.status_code == 404

    def test_config_not_found_raises_404(self):
        db = MagicMock()
        with (
            patch(f"{_SVC_CONFIG}.UserRepository.get_by_telegram_id", return_value=MagicMock()),
            patch(
                f"{_SVC_CONFIG}.UserTradingConfigRepository.get_by_user_id",
                return_value=None,
            ),
        ):
            with pytest.raises(HTTPException) as exc:
                UserTradingConfigService.update_config(db, 123, self._req())
        assert exc.value.status_code == 404

    def test_success_commits_and_refreshes(self):
        db = MagicMock()
        with (
            patch(f"{_SVC_CONFIG}.UserRepository.get_by_telegram_id", return_value=MagicMock()),
            patch(
                f"{_SVC_CONFIG}.UserTradingConfigRepository.get_by_user_id",
                return_value=MagicMock(),
            ),
            patch(
                f"{_SVC_CONFIG}.UserTradingConfigMapper.apply_update",
                return_value=MagicMock(),
            ),
            patch(f"{_SVC_CONFIG}.UserTradingConfigRepository.update"),
            patch(
                f"{_SVC_CONFIG}.UserTradingConfigMapper.to_response",
                return_value=MagicMock(),
            ),
        ):
            UserTradingConfigService.update_config(db, 123, self._req(mode=TradingMode.PAPER))
        db.commit.assert_called_once()
        db.refresh.assert_called_once()


class TestResetService:
    def _call(self, db=None, telegram_id=111, user=None, config=None):
        db = db or MagicMock()
        with (
            patch(f"{_SVC_RESET}.UserRepository.get_by_telegram_id", return_value=user),
            patch(
                f"{_SVC_RESET}.UserTradingConfigRepository.get_by_user_id",
                return_value=config,
            ),
            patch(
                f"{_SVC_RESET}.UserTradingConfigMapper.to_default_model",
                return_value=MagicMock(),
            ),
            patch(f"{_SVC_RESET}.PaperPositionRepository.delete_all_by_user_id"),
            patch(f"{_SVC_RESET}.UserResetLogRepository.create"),
            patch(f"{_SVC_RESET}.EventService.log"),
        ):
            return ResetService.reset_user(db, telegram_id)

    def test_user_not_found_raises_404(self):
        with pytest.raises(HTTPException) as exc:
            self._call(user=None, config=MagicMock())
        assert exc.value.status_code == 404

    def test_config_not_found_raises_404(self):
        with pytest.raises(HTTPException) as exc:
            self._call(user=MagicMock(), config=None)
        assert exc.value.status_code == 404

    def test_success_commits(self):
        db = MagicMock()
        self._call(db=db, user=MagicMock(), config=MagicMock())
        db.commit.assert_called_once()
