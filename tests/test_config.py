import pytest

from coding_agent.config import Config


def test_config_defaults() -> None:
    cfg = Config()
    assert cfg.model == "gemini-2.5-pro"
    assert cfg.max_tool_calls == 25
    assert cfg.max_model_calls == 50
    assert cfg.cmd_timeout == 60
    assert cfg.cmd_timeout_max == 300


def test_invalid_max_tool_calls() -> None:
    with pytest.raises(ValueError):
        Config(max_tool_calls=0)


def test_invalid_max_model_calls() -> None:
    with pytest.raises(ValueError):
        Config(max_model_calls=0)


def test_invalid_cmd_timeout() -> None:
    with pytest.raises(ValueError):
        Config(cmd_timeout=0)


def test_cmd_timeout_greater_than_max_timeout() -> None:
    with pytest.raises(ValueError):
        Config(cmd_timeout=400, cmd_timeout_max=300)
