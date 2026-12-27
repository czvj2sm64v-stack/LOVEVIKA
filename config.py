import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    token: str = os.getenv("BOT_TOKEN", "")
    db_path: str = os.getenv("DB_PATH", "kozyrpro.sqlite3")
    max_players: int = int(os.getenv("MAX_PLAYERS", "6"))
    daily_bonus: int = int(os.getenv("DAILY_BONUS", "50"))
    bonus_cooldown: int = int(os.getenv("BONUS_COOLDOWN", "86400"))