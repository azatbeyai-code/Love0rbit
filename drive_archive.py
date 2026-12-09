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
        self.root_folder_id = await self._find_folder("LoveOrbit") or await self._create_folder("LoveOrbit")
        return self.root_folder_id

    async def ensure_user_folder(self, user_id: int) -> str:
        root = await self.ensure_root_folder()
        name = f"user_{int(user_id)}"
        return await self._find_folder(name, root) or await self._create_folder(name, root)

    async def ensure_category_folder(self, user_id: int, category: str) -> str:
        user_folder = await self.ensure_user_folder(user_id)
        safe_category = category if category in {"profile", "chat", "report"} else "other"
        return await self._find_folder(safe_category, user_folder) or await self._create_folder(safe_category, user_folder)

    async def upload(self, user_id: int, category: str, filename: str,
                     mime_type: str, content: bytes) -> dict[str, str]:
        if not content:
            raise DriveArchiveError("Cannot archive an empty file")
        parent_id = await self.ensure_category_folder(user_id, category)
        boundary = "loveorbit_" + uuid.uuid4().hex
        safe_mime = mime_type or "application/octet-stream"
        metadata = {"name": filename[:180], "mimeType": safe_mime, "parents": [parent_id],
                    "description": f"LoveOrbit private media archive; owner Telegram ID {int(user_id)}"}
        body = (
            f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode()
            + json.dumps(metadata, ensure_ascii=False).encode("utf-8")
            + f"\r\n--{boundary}\r\nContent-Type: {safe_mime}\r\n\r\n".encode()
            + content + f"\r\n--{boundary}--".encode()
        )
        token = await self._token()
        timeout = aiohttp.ClientTimeout(total=180)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(
                self.UPLOAD_API, params={"uploadType": "multipart", "fields": "id,name,mimeType,webViewLink"},
                data=body, headers={"Authorization": f"Bearer {token}",
                                    "Content-Type": f"multipart/related; boundary={boundary}"},
            ) as response:
                result = await response.json(content_type=None)
                if response.status not in (200, 201) or not result.get("id"):
                    message = result.get("error", {}).get("message", str(result))
                    raise DriveArchiveError(f"Google Drive upload failed ({response.status}): {message}")
                return {"id": result["id"], "name": result.get("name", filename),
                        "mime_type": result.get("mimeType", safe_mime),
                        "web_view_link": result.get("webViewLink", "")}

    async def delete(self, file_id: str) -> None:
        await self._json_request("DELETE", f"{self.API}/files/{file_id}")
