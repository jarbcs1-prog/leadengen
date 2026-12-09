"""
Unit tests for config_loader.py — YAML config loader with ${ENV} substitution.
Pure logic tests using temp files; no external dependencies.
"""
import sys
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from config_loader import load_config, get_model_name, get_ollama_config


def write_tmp_config(tmp_path, content: str) -> Path:
    """Write config content to a temp file and return the path."""
    p = Path(tmp_path) / "config.yaml"
    p.write_text(content)
    return p


def write_tmp_env(tmp_path, content: str = "") -> Path:
    """Write .env content to a temp file and return the path."""
    p = Path(tmp_path) / ".env"
    p.write_text(content)
    return p


def test_load_config_basic(tmp_path):
    """Basic config loading with env var substitution."""
    config_content = """
ollama:
  base_url: "${OLLAMA_BASE_URL}"
  models:
    scout: "qwen2.5-coder:14b"
  timeout_seconds: 120
  temperature: 0.1
firecrawl:
  api_key: "${FIRECRAWL_API_KEY}"
  base_url: "https://api.firecrawl.dev/v1"
logging:
  log_file: "pipeline.log"
  log_level: "INFO"
"""
    env_content = "FIRECRAWL_API_KEY=test_key_123\nOLLAMA_BASE_URL=http://localhost:11434\n"
    cfg_path = write_tmp_config(tmp_path, config_content)
    env_path = write_tmp_env(tmp_path, env_content)

    config = load_config(str(cfg_path), str(env_path))
    assert config["ollama"]["base_url"] == "http://localhost:11434"
    assert config["ollama"]["models"]["scout"] == "qwen2.5-coder:14b"
    assert config["firecrawl"]["api_key"] == "test_key_123"
    assert config["logging"]["log_level"] == "INFO"
    print("  [OK] test_load_config_basic")


def test_load_config_missing_env_falls_back_to_template(tmp_path):
    """Missing .env falls back to .env.template."""
    config_content = """
ollama:
  base_url: "${OLLAMA_BASE_URL}"
firecrawl:
  api_key: "${FIRECRAWL_API_KEY}"
"""
    env_template_content = "FIRECRAWL_API_KEY=template_key_456\nOLLAMA_BASE_URL=http://template:9999\n"
    cfg_path = write_tmp_config(tmp_path, config_content)
    env_template_path = write_tmp_env(tmp_path, env_template_content)

    config = load_config(str(cfg_path), str(Path(tmp_path) / ".env"))
    assert config["ollama"]["base_url"] == "http://template:9999"
    assert config["firecrawl"]["api_key"] == "template_key_456"
    print("  [OK] test_load_config_missing_env_falls_back_to_template")


def test_load_config_missing_env_var_keeps_placeholder(tmp_path):
    """Missing env var keeps placeholder with warning printed."""
    config_content = """
ollama:
  base_url: "${NONEXISTENT_CONFIG_VAR}"
firecrawl:
  api_key: "${ANOTHER_NONEXISTENT_VAR}"
"""
    cfg_path = write_tmp_config(tmp_path, config_content)
    # No .env file at all, and neither var is in .env.template

    config = load_config(str(cfg_path), str(Path(tmp_path) / ".env"))
    assert config["ollama"]["base_url"] == "${NONEXISTENT_CONFIG_VAR}"
    assert config["firecrawl"]["api_key"] == "${ANOTHER_NONEXISTENT_VAR}"
    print("  [OK] test_load_config_missing_env_var_keeps_placeholder")


def test_get_model_name():
    """get_model_name returns correct model per stage."""
    config = {
        "ollama": {
            "models": {
                "scout": "qwen2.5-coder:14b",
                "researcher": "qwen3.5:4b",
                "profiler": "deepseek-r1:7b",
                "coordinator": "qwen2.5:7b",
            }
        }
    }
    assert get_model_name(config, "scout") == "qwen2.5-coder:14b"
    assert get_model_name(config, "researcher") == "qwen3.5:4b"
    assert get_model_name(config, "profiler") == "deepseek-r1:7b"
    assert get_model_name(config, "coordinator") == "qwen2.5:7b"
    assert get_model_name(config, "nonexistent") == "qwen2.5:7b"  # default
    print("  [OK] test_get_model_name")


def test_get_ollama_config():
    """get_ollama_config returns ollama section."""
    config = {
        "ollama": {
            "base_url": "http://localhost:11434",
            "models": {"scout": "qwen2.5-coder:14b"},
            "temperature": 0.1,
        }
    }
    ollama_config = get_ollama_config(config)
    assert ollama_config["base_url"] == "http://localhost:11434"
    assert ollama_config["models"]["scout"] == "qwen2.5-coder:14b"
    assert ollama_config["temperature"] == 0.1
    print("  [OK] test_get_ollama_config")


def test_get_ollama_config_empty():
    """get_ollama_config returns empty dict when no ollama section."""
    config = {}
    ollama_config = get_ollama_config(config)
    assert ollama_config == {}
    print("  [OK] test_get_ollama_config_empty")


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp_path:
        test_load_config_basic(tmp_path)
        test_load_config_missing_env_falls_back_to_template(tmp_path)
        test_load_config_missing_env_var_keeps_placeholder(tmp_path)

    test_get_model_name()
    test_get_ollama_config()
    test_get_ollama_config_empty()

    print("\n[OK] ALL CONFIG_LOADER TESTS PASSED!")
