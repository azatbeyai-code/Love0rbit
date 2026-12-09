"""Private Google Drive archive for user-submitted LoveOrbit media.

Uses a user-authorized OAuth refresh token (not a service account), keeps files
private, and never creates public sharing permissions.
"""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from typing import Any

import aiohttp


class DriveArchiveError(RuntimeError):
    pass


class GoogleDriveArchive:
    FOLDER_MIME = "application/vnd.google-apps.folder"
    API = "https://www.googleapis.com/drive/v3"
    UPLOAD_API = "https://www.googleapis.com/upload/drive/v3/files"

    def __init__(self, client_id: str = "", client_secret: str = "",
                 refresh_token: str = "", root_folder_id: str = "") -> None:
        self.client_id = client_id.strip()
        self.client_secret = client_secret.strip()
        self.refresh_token = refresh_token.strip()
        self.root_folder_id = root_folder_id.strip()
        self._access_token = ""
        self._token_expires_at = 0.0
        self._lock = asyncio.Lock()
        self._root_lock = asyncio.Lock()
        self._user_folder_lock = asyncio.Lock()
        self._category_folder_lock = asyncio.Lock()
        self._user_folders: dict[int, str] = {}
        self._category_folders: dict[tuple[int, str], str] = {}

    @property
    def configured(self) -> bool:
        return bool(self.client_id and self.client_secret and self.refresh_token)

    async def _token(self) -> str:
        if not self.configured:
            raise DriveArchiveError("Google Drive OAuth credentials are not configured")
        if self._access_token and time.monotonic() < self._token_expires_at - 60:
            return self._access_token
        async with self._lock:
            if self._access_token and time.monotonic() < self._token_expires_at - 60:
                return self._access_token
            timeout = aiohttp.ClientTimeout(total=30)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    "https://oauth2.googleapis.com/token",
                    data={"client_id": self.client_id, "client_secret": self.client_secret,
                          "refresh_token": self.refresh_token, "grant_type": "refresh_token"},
                ) as response:
                    payload = await response.json(content_type=None)
                    if response.status != 200 or not payload.get("access_token"):
                        raise DriveArchiveError(
                            "Google OAuth token refresh failed: "
                            + str(payload.get("error_description") or payload.get("error") or response.status)
                        )
                    self._access_token = payload["access_token"]
                    self._token_expires_at = time.monotonic() + int(payload.get("expires_in", 3600))
                    return self._access_token

    async def _json_request(self, method: str, url: str, *,
                            params: dict[str, str] | None = None,
                            body: dict[str, Any] | None = None) -> dict[str, Any]:
        token = await self._token()
        timeout = aiohttp.ClientTimeout(total=60)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.request(method, url, params=params, json=body,
                                       headers={"Authorization": f"Bearer {token}"}) as response:
                payload = await response.json(content_type=None) if response.status != 204 else {}
                if response.status not in (200, 201, 204):
                    message = payload.get("error", {}).get("message", str(payload))
                    raise DriveArchiveError(f"Google Drive API {response.status}: {message}")
                return payload

    async def _find_folder(self, name: str, parent_id: str | None = None) -> str | None:
        clauses = [f"name = '{name}'", f"mimeType = '{self.FOLDER_MIME}'", "trashed = false"]
        if parent_id:
            clauses.append(f"'{parent_id}' in parents")
        result = await self._json_request(
            "GET", f"{self.API}/files",
            params={"q": " and ".join(clauses), "pageSize": "100", "fields": "files(id,name)"},
        )
        files = result.get("files") or []
        return files[0]["id"] if files else None

    async def _create_folder(self, name: str, parent_id: str | None = None) -> str:
        body: dict[str, Any] = {"name": name, "mimeType": self.FOLDER_MIME}
        if parent_id:
            body["parents"] = [parent_id]
        result = await self._json_request("POST", f"{self.API}/files", body=body)
        folder_id = result.get("id")
        if not folder_id:
            raise DriveArchiveError("Google Drive did not return a folder ID")
        return folder_id

    async def ensure_root_folder(self) -> str:
        if self.root_folder_id:
            return self.root_folder_id
        async with self._root_lock:
            if not self.root_folder_id:
                self.root_folder_id = await self._find_folder("LoveOrbit") or await self._create_folder("LoveOrbit")
            return self.root_folder_id

    async def ensure_user_folder(self, user_id: int) -> str:
        user_id = int(user_id)
        if user_id in self._user_folders:
            return self._user_folders[user_id]
        async with self._user_folder_lock:
            if user_id in self._user_folders:
                return self._user_folders[user_id]
            root = await self.ensure_root_folder()
            name = f"user_{user_id}"
            folder_id = await self._find_folder(name, root) or await self._create_folder(name, root)
            self._user_folders[user_id] = folder_id
            return folder_id

    async def ensure_category_folder(self, user_id: int, category: str) -> str:
        safe_category = category if category in {"profile", "chat", "report", "backup"} else "other"
        cache_key = (int(user_id), safe_category)
        if cache_key in self._category_folders:
            return self._category_folders[cache_key]
        user_folder = await self.ensure_user_folder(user_id)
        async with self._category_folder_lock:
            if cache_key in self._category_folders:
                return self._category_folders[cache_key]
            folder_id = await self._find_folder(safe_category, user_folder) or await self._create_folder(safe_category, user_folder)
            self._category_folders[cache_key] = folder_id
            return folder_id

    @staticmethod
    def _uploaded_offset(range_header: str | None) -> int:
        if not range_header:
            return 0
        try:
            return int(range_header.rsplit("-", 1)[1]) + 1
        except (IndexError, ValueError):
            return 0

    async def upload(self, user_id: int, category: str, filename: str,
                     mime_type: str, content: bytes) -> dict[str, str]:
        """Upload with Drive resumable protocol so interrupted transfers can continue."""
        if not content:
            raise DriveArchiveError("Cannot archive an empty file")
        parent_id = await self.ensure_category_folder(user_id, category)
        safe_mime = mime_type or "application/octet-stream"
        metadata = {
            "name": filename[:180],
            "mimeType": safe_mime,
            "parents": [parent_id],
            "description": f"LoveOrbit private media archive; owner Telegram ID {int(user_id)}",
        }
        token = await self._token()
        timeout = aiohttp.ClientTimeout(total=180)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(
                self.UPLOAD_API,
                params={"uploadType": "resumable", "fields": "id,name,mimeType,webViewLink"},
                json=metadata,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json; charset=UTF-8",
                    "X-Upload-Content-Type": safe_mime,
                    "X-Upload-Content-Length": str(len(content)),
                },
            ) as response:
                if response.status not in (200, 201):
                    payload = await response.json(content_type=None)
                    message = payload.get("error", {}).get("message", str(payload))
                    raise DriveArchiveError(f"Google Drive upload session failed ({response.status}): {message}")
                session_uri = response.headers.get("Location")
                if not session_uri:
                    raise DriveArchiveError("Google Drive did not return a resumable upload URL")

            async def query_offset() -> tuple[int, dict[str, str] | None]:
                async with session.put(
                    session_uri,
                    data=b"",
                    headers={"Authorization": f"Bearer {token}", "Content-Range": f"*/{len(content)}"},
                ) as response:
                    if response.status in (200, 201):
                        return len(content), await response.json(content_type=None)
                    if response.status == 308:
                        return self._uploaded_offset(response.headers.get("Range")), None
                    detail = await response.text()
                    raise DriveArchiveError(f"Google Drive resume check failed ({response.status}): {detail[:500]}")

            offset = 0
            try:
                async with session.put(
                    session_uri,
                    data=content,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": safe_mime,
                        "Content-Length": str(len(content)),
                    },
                ) as response:
                    if response.status in (200, 201):
                        result = await response.json(content_type=None)
                        if result.get("id"):
                            return {
                                "id": result["id"],
                                "name": result.get("name", filename),
                                "mime_type": result.get("mimeType", safe_mime),
                                "web_view_link": result.get("webViewLink", ""),
                            }
                    elif response.status == 308:
                        offset = self._uploaded_offset(response.headers.get("Range"))
                    elif response.status >= 500:
                        offset, completed = await query_offset()
                        if completed and completed.get("id"):
                            return {
                                "id": completed["id"], "name": completed.get("name", filename),
                                "mime_type": completed.get("mimeType", safe_mime),
                                "web_view_link": completed.get("webViewLink", ""),
                            }
                    else:
                        detail = await response.text()
                        raise DriveArchiveError(f"Google Drive upload failed ({response.status}): {detail[:500]}")
            except (aiohttp.ClientError, asyncio.TimeoutError):
                offset, completed = await query_offset()
                if completed and completed.get("id"):
                    return {
                        "id": completed["id"], "name": completed.get("name", filename),
                        "mime_type": completed.get("mimeType", safe_mime),
                        "web_view_link": completed.get("webViewLink", ""),
                    }

            chunk_size = 4 * 1024 * 1024
            attempts = 0
            while offset < len(content):
                end = min(offset + chunk_size, len(content)) - 1
                chunk = content[offset:end + 1]
                try:
                    async with session.put(
                        session_uri,
                        data=chunk,
                        headers={
                            "Authorization": f"Bearer {token}",
                            "Content-Type": safe_mime,
                            "Content-Length": str(len(chunk)),
                            "Content-Range": f"bytes {offset}-{end}/{len(content)}",
                        },
                    ) as response:
                        if response.status in (200, 201):
                            result = await response.json(content_type=None)
                            if result.get("id"):
                                return {
                                    "id": result["id"], "name": result.get("name", filename),
                                    "mime_type": result.get("mimeType", safe_mime),
                                    "web_view_link": result.get("webViewLink", ""),
                                }
                        elif response.status == 308:
                            next_offset = self._uploaded_offset(response.headers.get("Range"))
                            if next_offset <= offset:
                                raise DriveArchiveError("Google Drive did not advance the resumable upload")
                            offset = next_offset
                            attempts = 0
                            continue
                        elif response.status >= 500:
                            offset, completed = await query_offset()
                            if completed and completed.get("id"):
                                result = completed
                                return {
                                    "id": result["id"], "name": result.get("name", filename),
                                    "mime_type": result.get("mimeType", safe_mime),
                                    "web_view_link": result.get("webViewLink", ""),
                                }
                        else:
                            detail = await response.text()
                            raise DriveArchiveError(f"Google Drive chunk upload failed ({response.status}): {detail[:500]}")
                except (aiohttp.ClientError, asyncio.TimeoutError):
                    offset, completed = await query_offset()
                    if completed and completed.get("id"):
                        result = completed
                        return {
                            "id": result["id"], "name": result.get("name", filename),
                            "mime_type": result.get("mimeType", safe_mime),
                            "web_view_link": result.get("webViewLink", ""),
                        }
                attempts += 1
                if attempts >= 3:
                    raise DriveArchiveError("Google Drive upload could not be resumed after three attempts")
            raise DriveArchiveError("Google Drive upload ended without a file ID")

    async def delete(self, file_id: str) -> None:
        await self._json_request("DELETE", f"{self.API}/files/{file_id}")
