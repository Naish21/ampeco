import os
import sys
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr

# Determine if we are running in a frozen bundle (PyInstaller)
if getattr(sys, 'frozen', False):
    APP_ROOT = Path(sys._MEIPASS)
else:
    APP_ROOT = Path(__file__).parent.parent

class Settings(BaseSettings):
    # App Settings
    APP_NAME: str = "Ampeco Desktop"
    APP_VERSION: str = "1.0.0"
    
    # Ampeco API
    AMPECO_API_KEY: SecretStr = Field(default=SecretStr(""), description="Ampeco API Token")
    AMPECO_BASE_URL: str = "https://ambelectrolineres.eu.charge.ampeco.tech/public-api/resources"
    
    # Proxy
    USE_PROXY: bool = False
    HTTP_PROXY: str = ""
    HTTPS_PROXY: str = ""

    # Database
    # Default to a db file in the user's home directory or app directory
    DUCKDB_PATH: str = Field(default=str(Path.home() / "ampeco_data.duckdb"))
    
    # Paths
    # Paths
    DOWNLOAD_DIR: str = Field(default=str(Path.home() / "Downloads" / "Ampeco"))
    INVOICES_PATH: str = Field(default=str(Path.home() / "Downloads" / "Ampeco" / "invoices"))
    RECEIPTS_PATH: str = Field(default=str(Path.home() / "Downloads" / "Ampeco" / "receipts"))
    XML_OUTPUT_PATH: str = Field(default=str(Path.home() / "Downloads" / "Ampeco" / "xml"))
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def database_path(self) -> Path:
        return Path(self.DUCKDB_PATH)

    def get_proxies(self) -> dict | None:
        if not self.USE_PROXY:
            return None
        
        proxies = {}
        if self.HTTP_PROXY:
            proxies["http://"] = self.HTTP_PROXY
        if self.HTTPS_PROXY:
            proxies["https://"] = self.HTTPS_PROXY
            
        # Fallback if just one is set or generic 'all' is needed? 
        # For httpx, we usually pass dictionary like: {"http://": "...", "https://": "..."}
        # If user sets one proxy for all, we might need to handle that.
        # But per specs, simple configuration.
        return proxies if proxies else None

# Global settings instance
settings = Settings()

def save_settings_to_env(new_settings: dict):
    """
    Helper to persist critical settings to .env file for next run.
    This is a simple implementation. In a packaged app, 
    we might prefer a user config directory (e.g. AppData/XDG_CONFIG_HOME).
    """
    env_path = Path(".env")
    lines = []
    
    # Read existing to preserve comments? 
    # For now, simplistic overwrite/append logic or just re-write all known fields.
    
    # Let's read what we can, but honestly, re-writing cleanly is safer.
    
    with open(env_path, "w") as f:
        for key, value in new_settings.items():
            f.write(f"{key}={value}\n")
