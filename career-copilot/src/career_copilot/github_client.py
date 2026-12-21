"""
GitHub API client for evidence engine.

Uses authenticated REST API with token for higher rate limits.
Caches responses to disk to avoid repeated calls.
"""

import asyncio
import json
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from githubkit import GitHub
from githubkit.exception import GitHubException

from .config import get_config


class GitHubClient:
    """Async GitHub API client with caching."""

    def __init__(self, token: str):
        self.token = token
        self.config = get_config()
        self.github = GitHub(token)
        self._cache_dir = Path(self.config.paths.data_dir) / "github_cache"
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                headers={"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json"},
                timeout=30.0,
                limits=httpx.Limits(max_connections=10),
            )
        return self._client

    def _cache_key(self, endpoint: str, params: dict | None = None) -> str:
        """Generate cache key for request."""
        key_data = f"{endpoint}:{json.dumps(params or {}, sort_keys=True)}"
        return hashlib.sha256(key_data.encode()).hexdigest()[:32]

    def _get_cached(self, key: str) -> Any | None:
        """Get cached response if not expired."""
        cache_file = self._cache_dir / f"{key}.json"
        if not cache_file.exists():
            return None

        try:
            data = json.loads(cache_file.read_text())
            cached_at = datetime.fromisoformat(data["cached_at"])
            if datetime.now() - cached_at > timedelta(hours=self.config.github.cache_ttl_hours):
                return None
            return data["response"]
        except (json.JSONDecodeError, KeyError, ValueError):
            return None

    def _set_cache(self, key: str, response: Any) -> None:
        """Cache response."""
        cache_file = self._cache_dir / f"{key}.json"
        data = {
            "cached_at": datetime.now().isoformat(),
            "response": response,
        }
        cache_file.write_text(json.dumps(data))

    async def _request(self, method: str, url: str, params: dict | None = None, use_cache: bool = True) -> Any:
        """Make HTTP request with caching."""
        cache_key = self._cache_key(url, params)

        if use_cache:
            cached = self._get_cached(cache_key)
            if cached is not None:
                return cached

        response = await self.client.request(method, url, params=params)
        response.raise_for_status()
        data = response.json()

        if use_cache:
            self._set_cache(cache_key, data)

        return data

    async def get_user_repos(
        self,
        username: str,
        max_repos: int = 50,
        include_forks: bool = False,
        include_archived: bool = False,
    ) -> list[Any]:
        """Get user's repositories."""
        all_repos = []
        page = 1
        per_page = 100

        while len(all_repos) < max_repos:
            url = f"https://api.github.com/users/{username}/repos"
            params = {
                "page": page,
                "per_page": per_page,
                "sort": "pushed",
                "direction": "desc",
            }
            data = await self._request("GET", url, params)

            if not data:
                break

            for repo in data:
                if not include_forks and repo.get("fork"):
                    continue
                if not include_archived and repo.get("archived"):
                    continue
                all_repos.append(repo)
                if len(all_repos) >= max_repos:
                    break

            page += 1

        return all_repos[:max_repos]

    async def get_repo_languages(self, full_name: str) -> dict[str, int]:
        """Get repository languages."""
        url = f"https://api.github.com/repos/{full_name}/languages"
        return await self._request("GET", url)

    async def get_repo_contents(self, full_name: str, path: str = "") -> list[dict]:
        """Get repository contents."""
        url = f"https://api.github.com/repos/{full_name}/contents/{path}"
        return await self._request("GET", url)

    async def get_file_content(self, full_name: str, path: str) -> str | None:
        """Get file content (decoded from base64)."""
        import base64
        url = f"https://api.github.com/repos/{full_name}/contents/{path}"
        data = await self._request("GET", url)
        if data and data.get("encoding") == "base64":
            return base64.b64decode(data["content"]).decode("utf-8", errors="ignore")
        return None

    async def close(self) -> None:
        """Close HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> "GitHubClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()