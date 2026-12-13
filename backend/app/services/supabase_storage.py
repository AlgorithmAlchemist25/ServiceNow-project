import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client, Client

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")

class StorageConfigurationError(RuntimeError):
    """Raised only when an attachment operation needs unconfigured Supabase storage."""


class _LazySupabaseClient:
    """Defer SDK and network-client setup until a storage feature is actually used."""

    def __init__(self) -> None:
        self._client: Client | None = None

    @property
    def storage(self):
        if self._client is None:
            project_url = os.getenv("SUPABASE_URL", "").strip()
            secret_key = os.getenv("SUPABASE_SECRET_KEY", "").strip()
            if not project_url or not secret_key:
                raise StorageConfigurationError(
                    "Supabase storage is not configured. Set SUPABASE_URL and "
                    "SUPABASE_SECRET_KEY to enable attachment operations."
                )
            self._client = create_client(project_url, secret_key)
        return self._client.storage


supabase = _LazySupabaseClient()

STORAGE_BUCKET = "ticket-attachments"
