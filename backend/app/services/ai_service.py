
import sys
from pathlib import Path

# Find the project root.
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Add the AI engine's parent directory to Python's import path.
AI_ENGINE_DIR = PROJECT_ROOT / "ai-engine"

if str(AI_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_ENGINE_DIR))

# Import the existing AI service.
from src.ai_service import (
    UniGuideAIService,
    AIServiceInitializationError,
)

# Initialize the AI service once.
try:
    ai_service = UniGuideAIService()
    print("UniGuide AI engine loaded successfully.")

except AIServiceInitializationError as error:
    raise RuntimeError(
        f"Could not initialize UniGuide AI engine: {error}"
    ) from error
