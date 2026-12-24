"""Mock provider — deterministic, offline, สำหรับ unit/integration tests เท่านั้น.

ห้ามใช้ใน production pipeline จริง (ไม่มีใน manager registry)
"""
from __future__ import annotations

import json

from ..core.errors import ProviderConfigError


class MockProvider:
    id = "mock"
    remote_processing = False

    def __init__(self, responses: dict[str, str] | None = None, fail_with: Exception | None = None):
        self.responses = responses or {}
        self.fail_with = fail_with
        self.calls: list[dict] = []

    async def health_check(self) -> bool:
        return self.fail_with is None

    async def list_models(self) -> list[str]:
        return ["mock-model-th", "mock-model-en"]

    async def generate(self, model: str, messages: list[dict], *, temperature: float = 0.2) -> str:
        from ..licensing import require_active

        require_active()
        if self.fail_with:
            raise self.fail_with
        self.calls.append({"model": model, "messages": messages, "temperature": temperature})
        user_content = messages[-1]["content"] if messages else ""
        if isinstance(user_content, list):
            # T402 vision format: content parts -> join text parts for dispatch
            user_content = " ".join(
                p.get("text", "") for p in user_content
                if isinstance(p, dict) and p.get("type") == "text")
        # deterministic: echo a structured JSON if the prompt asks for chapters
        if "CHAPTERS_JSON" in user_content:
            return json.dumps(
                {
                    "chapters": [
                        {
                            "title": "บททดสอบ",
                            "start_segment_id": 0,
                            "end_segment_id": 1,
                            "summary": "สรุปจาก segment ทดสอบ",
                            "key_points": ["ประเด็น A", "ประเด็น B"],
                        }
                    ],
                    "overview": "ภาพรวมทดสอบ",
                    "takeaways": ["เข้าใจภาพรวมของเนื้อหา"],
                    "glossary": [{"term": "term1", "definition": "คำอธิบาย term1"}],
                    "limitations": [],
                },
                ensure_ascii=False,
            )
        if "OVERVIEW_JSON" in user_content:
            return json.dumps(
                {
                    "overview": "สรุปภาพรวมทดสอบ",
                    "takeaways": ["ข้อ Learn 1"],
                    "glossary": [],
                    "limitations": [],
                    "review_questions": ["คำถามทบทวนทดสอบ: ประเด็นสำคัญคืออะไร?"],
                },
                ensure_ascii=False,
            )
        if "VISION_JSON" in user_content:
            return json.dumps(
                {
                    "description": "สไลด์ทดสอบ: หัวเรื่องและ bullet สั้นๆ",
                    "contains_code": False,
                    "uncertain_spans": ["ตัวเลขท้ายสไลด์ [ไม่ชัด]"],
                },
                ensure_ascii=False,
            )
        return self.responses.get(model, f"mock response for {model}")

    @staticmethod
    def assert_not_used_in_production() -> None:
        """Guard: production pipeline must reject mock provider."""
        raise ProviderConfigError("mock provider ใช้ได้เฉพาะใน tests")
