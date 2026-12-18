"""Unified media storage abstraction (local disk, Supabase Storage, Google Cloud Storage)."""

from .media import MediaStorage, MediaStorageError

__all__ = ["MediaStorage", "MediaStorageError"]
