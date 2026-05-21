"""
Test configuration settings.

To get API_ID and API_HASH:
1. Go to https://my.telegram.org/apps
2. Create an application
3. Copy API_ID and API_HASH

SESSION_STRING is generated on first run - save it to reuse session.
"""
import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv


# Load test environment
load_dotenv("tests/.env")


@dataclass
class TestSettings:
    """Test configuration from environment variables."""
    
    # Telegram API credentials (from https://my.telegram.org/apps)
    API_ID: int = int(os.getenv("API_ID", "0"))
    API_HASH: str = os.getenv("API_HASH", "")
    
    # Phone number for authentication (with country code, e.g. +79001234567)
    PHONE_NUMBER: str = os.getenv("PHONE_NUMBER", "")
    
    # Session string (auto-generated on first run, save to reuse)
    SESSION_STRING: Optional[str] = os.getenv("SESSION_STRING", None)
    
    # Bot username to test (without @)
    BOT_USERNAME: str = os.getenv("BOT_USERNAME", "")
    
    # Timeouts
    MESSAGE_TIMEOUT: float = float(os.getenv("MESSAGE_TIMEOUT", "10"))
    BUTTON_CLICK_DELAY: float = float(os.getenv("BUTTON_CLICK_DELAY", "0.5"))
    
    def validate(self) -> None:
        """Validate that all required settings are present."""
        errors = []
        
        if not self.API_ID:
            errors.append("API_ID is required (get from https://my.telegram.org/apps)")
        if not self.API_HASH:
            errors.append("API_HASH is required (get from https://my.telegram.org/apps)")
        if not self.PHONE_NUMBER:
            errors.append("PHONE_NUMBER is required (e.g. +79001234567)")
        if not self.BOT_USERNAME:
            errors.append("BOT_USERNAME is required (your bot's username without @)")
        
        if errors:
            raise ValueError("Test configuration errors:\n" + "\n".join(f"  - {e}" for e in errors))
