"""Central configuration for RoAgent."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
REPORTS_DIR = PROJECT_ROOT / "reports"
DB_PATH = DATA_DIR / "snapshots.db"

# Roblox chart sorts to scan each run
SORTS = [
    "top-trending",
    "up-and-coming",
    "top-playing-now",
    "top-revisited",
]

# How many games to keep per sort (the API returns ~40-50 per page)
GAMES_PER_SORT = 40

# How many of the top games (by CCU) get deep enrichment (gamepass prices)
DEEP_ENRICH_TOP_N = 15
GAMEPASS_PRICE_LOOKUPS_PER_GAME = 8

# Claude analysis
MODEL = "claude-opus-4-8"
MAX_TOKENS = 32000
WEB_SEARCH_MAX_USES = 10

# Revenue estimation assumptions (documented in every report)
# CCU -> DAU multiplier: community rule of thumb is 15-25x for most genres
CCU_TO_DAU_LOW = 15
CCU_TO_DAU_HIGH = 25
# ARPDAU in USD gross (before Roblox's ~75% cut is already reflected via DevEx):
# these are *developer take-home* bands derived from DevEx rate ($0.0038/Robux)
# and typical Robux spend per DAU across monetization depth tiers.
ARPDAU_USD = {
    "light": (0.005, 0.015),   # few/no gamepasses, social hangout games
    "medium": (0.015, 0.04),   # standard gamepass + devproduct mix
    "heavy": (0.04, 0.10),     # simulator/gacha-style aggressive monetization
}
