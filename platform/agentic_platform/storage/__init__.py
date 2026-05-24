"""Supabase-shaped storage contracts and local test doubles."""

from agentic_platform.storage.memory import InMemoryPlatformStore
from agentic_platform.storage.supabase_store import SupabasePlatformStore

__all__ = ["InMemoryPlatformStore", "SupabasePlatformStore"]
