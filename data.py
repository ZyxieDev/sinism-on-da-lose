"""
Central data-path resolver.

On Railway, set the DATA_DIR environment variable to the path of a
persistent volume mount (e.g. /data).  Without it the files land next
to bot.py, which works locally but is wiped on every Railway redeploy.

Railway setup:
  1. Dashboard → your service → Volumes → Add Volume
  2. Mount path: /data
  3. Add environment variable:  DATA_DIR=/data
"""
import os

DATA_DIR = os.environ.get("DATA_DIR", os.path.dirname(os.path.abspath(__file__)))
os.makedirs(DATA_DIR, exist_ok=True)

def data_path(filename: str) -> str:
    return os.path.join(DATA_DIR, filename)

# All shared file paths — import from here instead of hardcoding strings
SETTINGS_FILE     = data_path("guild_settings.json")
WHITELIST_FILE    = data_path("whitelist.json")
MESSAGE_COUNTS    = data_path("message_counts.json")
BOOST_COUNTS      = data_path("boost_counts.json")
BOOST_KEYS        = data_path("boost_keys.json")
SWEAR_STRIKES     = data_path("swear_strikes.json")
