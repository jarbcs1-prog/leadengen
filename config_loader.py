"""
Configuration loader: reads config.yaml and substitutes ${ENV_VAR} from .env file.
"""
import os
import yaml
import logging
from pathlib import Path
from typing import Any, Dict
from dotenv import load_dotenv


def load_config(config_path: str = "config.yaml", env_path: str = ".env") -> Dict[str, Any]:
    """
    Load YAML config and substitute environment variables from .env file.
    
    Args:
        config_path: Path to config.yaml
        env_path: Path to .env file
        
    Returns:
        Parsed config dict with env vars substituted
    """
    # Load .env file
    env_file = Path(env_path)
    if env_file.exists():
        load_dotenv(env_file, override=True)
    else:
        # Try template as fallback
        template = Path(".env.template")
        if template.exists():
            load_dotenv(template, override=True)
    
    # Load YAML
    with open(config_path, 'r') as f:
        config_text = f.read()
    
    # Substitute ${VAR} patterns
    def substitute_env_vars(text: str) -> str:
        import re
        pattern = r'\$\{([^}]+)\}'
        
        def replace(match):
            var_name = match.group(1)
            value = os.getenv(var_name)
            if value is None:
                print(f"⚠️  Warning: Environment variable '{var_name}' not set")
                return match.group(0)  # Keep original if not found
            return value
        
        return re.sub(pattern, replace, text)
    
    config_text = substitute_env_vars(config_text)
    config = yaml.safe_load(config_text)
    
    # Configure logging based on config
    logging_config = config.get('logging', {})
    log_file = logging_config.get('log_file', 'pipeline.log')
    log_level = getattr(logging, logging_config.get('log_level', 'INFO').upper(), logging.INFO)
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ],
        force=True  # Override any existing configuration
    )
    
    return config


def get_model_name(config: Dict[str, Any], stage: str) -> str:
    """Get the Ollama model name for a specific stage."""
    return config.get('ollama', {}).get('models', {}).get(stage, 'qwen2.5:7b')


def get_ollama_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """Get Ollama configuration."""
    return config.get('ollama', {})


if __name__ == "__main__":
    # Test loading
    cfg = load_config()
    print("✅ Config loaded successfully")
    print(f"Scout model: {get_model_name(cfg, 'scout')}")
    print(f"Researcher model: {get_model_name(cfg, 'researcher')}")
    print(f"Profiler model: {get_model_name(cfg, 'profiler')}")
    print(f"Coordinator model: {get_model_name(cfg, 'coordinator')}")
    print(f"Firecrawl key set: {'FIRECRAWL_API_KEY' in os.environ and os.environ['FIRECRAWL_API_KEY'] != 'your_firecrawl_key_here'}")
    print(f"Companies House key set: {'COMPANIES_HOUSE_API_KEY' in os.environ and os.environ['COMPANIES_HOUSE_API_KEY'] != 'your_ch_key_here'}")