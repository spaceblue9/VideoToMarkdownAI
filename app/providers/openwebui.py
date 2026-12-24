"""Open WebUI provider (priority P0).

Endpoints ตามการ deploy ทั่วไป: GET {prefix}/api/models, POST {prefix}/api/chat/completions
ต้อง verify กับ Open WebUI version ที่ deploy จริง (gate AC-08..AC-10)
API key มาจาก credential vault เท่านั้น — ไม่อยู่ใน config/args
"""
from __future__ import annotations

import logging

import httpx

from ..core.config import ProviderConfig
from ..core.errors import (
    ProviderAuthError,
    ProviderConfigError,
    ProviderRateLimited,
    ProviderServerError,
    ResponseFormatError,
)
from ..storage import secrets
from .base import detect_system_proxy, http_client, translate_http_error, with_retry

logger = logging.getLogger(__name__)


class OpenWebUIProvider:
    id = "openwebui"
    remote_processing = True  # อาจ proxy ไป cloud LLM — ต้อง confirm กับ admin

    def __init__(self, config: ProviderConfig, client_factory=None):
        config.validate_for_use()
        if config.provider_id != self.id:
            raise ProviderConfigError(f"expect provider_id={self.id}, got {config.provider_id}")
        self.config = config
        self._client_factory = client_factory or (
            lambda: http_client(config.timeout_seconds, config.ca_bundle_path,
                                config.proxy_url)
        )
        self._headers = {"Content-Type": "application/json"}
        key = secrets.get_api_key(self.id)
        if key:
            self._headers["Authorization"] = f"Bearer {key}"

    def _url(self, path: str) -> str:
        base = self.config.base_url.rstrip("/")
        prefix = self.config.api_prefix.strip("/")
        return f"{base}/{prefix}/{path.lstrip('/')}" if prefix else f"{base}/{path.lstrip('/')}"

    async def diagnose(self) -> tuple[bool, str]:
        """ตรวจการเชื่อมต่อแบบรายงานสาเหตุจริง — คืน (ok, detail) สำหรับ Test Connection.

        บั๊ก #39: ``health_check`` เดิมตอบ True ทุกครั้งที่ status 200 — รวมกรณีที่
        ``api_prefix`` ผิดแล้ว server ตอบ **หน้า HTML ของ SPA แทน API** (catch-all
        route) → ผู้ใช้เห็น "สำเร็จ" แต่ Fetch Models/generate ล้ม JSONDecodeError/405
        วิธีนี้แยกกรณีนั้นออก + บอกสาเหตุอื่น (TLS/401/timeout/5xx) แบบเจาะจง
        """
        url = self._url("/api/models")
        # บั๊ก #57: การล้มเหลวของ Test Connection ไม่ทิ้งร่องรอยใน app.log เลย
        # (httpx บันทึกเฉพาะคำขอที่ได้ HTTP response; TLS/TCP fail = log ว่างเปล่า)
        # → บันทึก url + ค่าที่ส่งผลต่อ TLS (ca_bundle/proxy จากฟอร์มตอนกด) +
        # exception เต็ม เพื่อให้วินิจฉัยได้โดยไม่ต้อง reproduce (เคสจริง 2026-12-18:
        # ผู้ใช้เห็น ERR19 แต่ probe ตรง ๆ ผ่าน → ต้องเห็นค่าจริงที่แอปใช้)
        logger.info("diagnose: url=%s ca_bundle=%s proxy=%s", url,
                    self.config.ca_bundle_path or "(empty)",
                    self.config.proxy_url or "(empty)")
        try:
            async with self._client_factory() as client:
                r = await client.get(url, headers=self._headers)
        except httpx.TimeoutException as e:
            logger.warning("diagnose: timeout url=%s err=%r", url, e, exc_info=True)
            return False, (f"หมดเวลาเชื่อมต่อ server ({type(e).__name__}) — "
                           f"ตรวจ network/proxy หรือเพิ่ม timeout")
        except httpx.ConnectError as e:
            logger.warning("diagnose: connect_error url=%s err=%r", url, e, exc_info=True)
            # บั๊ก #56: httpx รายงาน TLS verify failure เป็น ConnectError ด้วย
            # (เช่น ช่อง CA bundle ว่าง/ผิด → certifi ตรวจไม่ผ่าน CA เอกชนอย่าง
            # "Open WebUI Local CA") ข้อความเดิมบอก "เชื่อมต่อไม่ได้/server ไม่ทำงาน"
            # ทั้งสองกรณี → misleading (เคสจริง 2026-12-18: server ทำงานปกติแต่
            # ข้อความบอกว่าไม่ทำงาน) — แยกสาเหตุจริง: TLS/cert vs network
            msg = str(e)
            # บั๊ก #58: แจ้งเมื่อเครื่องมี system proxy เปิดอยู่ (เช่น องค์กรบังคับ
            # MITM proxy) — แอปไม่สืบทอด proxy นั้นเงียบ ๆ แต่ผู้ใช้กรอกช่อง Proxy ได้
            sys_proxy = detect_system_proxy()
            proxy_hint = (f" หมายเหตุ: พบ system proxy ของเครื่อง ({sys_proxy}) — "
                          f"ถ้าเครือข่ายบังคับ proxy ให้กรอกช่อง 'Proxy URL' "
                          f"(และอาจต้องเพิ่ม CA ของ proxy ในช่อง 'CA bundle' ด้วย)") if sys_proxy else ""
            if "ssl" in msg.lower() or "certificate" in msg.lower():
                return False, (f"TLS/ใบรับรองไม่ผ่าน ({msg[:160]}) — "
                               f"ตรวจว่าช่อง 'CA bundle' ชี้ไฟล์ .pem ของ server ถูกต้อง "
                               f"(ใบรับรองลงนามเอง); ตัว server อาจยังทำงานปกติ{proxy_hint}")
            return False, (f"เชื่อมต่อ server ไม่ได้ ({msg[:160]}) — "
                           f"ตรวจ base_url หรือว่า server ยังไม่ทำงาน{proxy_hint}")
        except httpx.HTTPError as e:
            logger.warning("diagnose: http_error url=%s err=%r", url, e, exc_info=True)
            return False, (f"เชื่อมต่อ/TLS ล้มเหลว ({type(e).__name__}: {str(e)[:160]}) — "
                           f"ตรวจ CA bundle/cert ของ server หรือ service ตัวเอง")
        if r.status_code != 200:
            logger.warning("diagnose: status url=%s status=%s", url, r.status_code)
        if r.status_code in (401, 403):
            return False, (f"server ตอบ HTTP {r.status_code} — API key ไม่ถูกต้องหรือยังไม่ได้ตั้ง "
                           f"(ใส่ API key แล้วกด \"บันทึกการตั้งค่า\")")
        if r.status_code == 429:
            return False, "server ตอบ HTTP 429 — ถูกจำกัดอัตรา (rate limit) ลองใหม่ภายหลัง"
        if r.status_code >= 500:
            return False, f"server ตอบ HTTP {r.status_code} — ข้อผิดพลาดฝั่ง server"
        if r.status_code != 200:
            return False, f"server ตอบ HTTP {r.status_code} จาก {url}"
        # 200 แต่ต้องเป็น API JSON จริง — ไม่ใช่หน้า HTML ของ SPA (api_prefix ผิด)
        content_type = r.headers.get("content-type", "").lower()
        if "html" in content_type or r.text.lstrip()[:1] == "<":
            logger.warning("diagnose: html_catchall url=%s content_type=%s", url, content_type)
            return False, (f"{url} ตอบหน้า HTML ไม่ใช่ API JSON — ส่วนใหญ่เกิดจากช่อง "
                           f"'API prefix' ต้องเว้นว่าง (กรอกเฉพาะเมื่อ server อยู่ใต้ subpath)")
        logger.info("diagnose: ok url=%s", url)
        return True, "เชื่อมต่อสำเร็จ — provider ตอบ API ได้ปกติ"

    async def health_check(self) -> bool:
        ok, _detail = await self.diagnose()
        return ok

    async def list_models(self) -> list[str]:
        async def call():
            try:
                async with self._client_factory() as client:
                    r = await client.get(self._url("/api/models"), headers=self._headers)
            except httpx.HTTPError as e:
                raise translate_http_error(e) from e
            if r.status_code in (401, 403):
                raise ProviderAuthError(f"HTTP {r.status_code}")
            if r.status_code == 429:
                raise ProviderRateLimited("HTTP 429")
            if r.status_code >= 500:
                raise ProviderServerError(f"HTTP {r.status_code}")
            if r.status_code != 200:
                raise ProviderConfigError(f"GET /api/models -> HTTP {r.status_code}: {r.text[:200]}")
            data = r.json()
            items = data.get("data", data) if isinstance(data, dict) else data
            ids = []
            for item in items if isinstance(items, list) else []:
                if isinstance(item, dict) and item.get("id"):
                    ids.append(str(item["id"]))
                elif isinstance(item, str):
                    ids.append(item)
            return ids

        return await with_retry(call, max_retries=self.config.max_retries)

    async def generate(self, model: str, messages: list[dict], *, temperature: float = 0.2) -> str:
        from ..licensing import require_active

        require_active()
        if not model:
            model = self.config.model_id
        payload = {"model": model, "messages": messages, "stream": False, "temperature": temperature}

        async def call():
            try:
                async with self._client_factory() as client:
                    r = await client.post(self._url("/api/chat/completions"), json=payload, headers=self._headers)
            except httpx.HTTPError as e:
                raise translate_http_error(e) from e
            if r.status_code in (401, 403):
                raise ProviderAuthError(f"HTTP {r.status_code}")
            if r.status_code == 429:
                raise ProviderRateLimited("HTTP 429")
            if r.status_code >= 500:
                raise ProviderServerError(f"HTTP {r.status_code}")
            if r.status_code != 200:
                raise ProviderConfigError(f"chat completions -> HTTP {r.status_code}: {r.text[:200]}")
            try:
                data = r.json()
                content = data["choices"][0]["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError) as e:
                raise ResponseFormatError(f"รูปแบบคำตอบผิดปกติ: {e}; body={r.text[:200]}") from e
            if not isinstance(content, str) or not content.strip():
                raise ResponseFormatError("คำตอบว่าง")
            return content

        return await with_retry(call, max_retries=self.config.max_retries)
