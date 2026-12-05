import os

from dotenv import load_dotenv

load_dotenv()

PRODUCTION = os.environ.get("PRODUCTION", "false").lower() == "true"
