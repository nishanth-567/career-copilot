"""
Greenhouse Adapter - lowest difficulty, hosted/embedded forms.
"""

from typing import Any
from playwright.async_api import Page
from .base import BaseAdapter, FormField, FormSnapshot


class GreenhouseAdapter(BaseAdapter):
    """Greenhouse job board adapter."""

    portal_name = "greenhouse"
    base_domains = ["greenhouse.io", "boards.greenhouse.io"]

    async def detect_form(self, page: Page) -> list[FormField]:
        """Detect Greenhouse form fields."""
        # Greenhouse forms are often in iframes or embedded
        fields = []

        # Wait for form to load
        await page.wait_for_selector("form, iframe", timeout=10000)

        # Check for iframe
        iframes = await page.locator("iframe").all()
        for iframe in iframes:
            src = await iframe.get_attribute("src")
            if src and "greenhouse.io" in src:
                # Switch to iframe context
                frame = await (await iframe.element_handle()).content_frame()
                if frame:
                    fields.extend(await self._extract_greenhouse_fields(frame))
                break

        # Also check main page
        if not fields:
            fields.extend(await self._extract_greenhouse_fields(page))

        return fields

    async def _extract_greenhouse_fields(self, context) -> list[FormField]:
        """Extract fields from Greenhouse form context."""
        fields = []
        elements = await context.locator(
            'input:not([type="hidden"]), select, textarea, '
            '[data-testid*="field"], [data-field-id]'
        ).all()

        for element in elements:
            try:
                name = await element.get_attribute("name") or ""
                field_type = await element.get_attribute("type") or "text"
                required = await element.get_attribute("required") is not None
                placeholder = await element.get_attribute("placeholder")

                # Greenhouse-specific: data-field-id
                field_id = await element.get_attribute("data-field-id") or name

                # Get label
                label = await self._get_greenhouse_label(context, element, field_id)

                # Get options for select
                options = None
                if field_type == "select" or await element.evaluate("el => el.tagName") == "SELECT":
                    options = await element.locator("option").all_inner_texts()

                if field_id:
                    fields.append(FormField(
                        name=field_id,
                        label=label,
                        field_type=field_type,
                        required=required,
                        options=options,
                        placeholder=placeholder,
                    ))
            except Exception:
                continue

        return fields

    async def _get_greenhouse_label(self, context, element, field_id: str) -> str:
        """Get label for Greenhouse field."""
        # Try data-field-label
        label_attr = await element.get_attribute("data-field-label")
        if label_attr:
            return label_attr

        # Try associated label
        element_id = await element.get_attribute("id")
        if element_id:
            label = context.locator(f'label[for="{element_id}"]').first
            if await label.count() > 0:
                return (await label.inner_text()).strip()

        # Try parent label
        parent_label = element.locator("xpath=ancestor::label").first
        if await parent_label.count() > 0:
            return (await parent_label.inner_text()).strip()

        # Try nearby text
        return field_id.replace("_", " ").title()

    async def fill_form(
        self,
        page: Page,
        field_mappings: dict[str, dict[str, Any]],
    ) -> tuple[list[dict], list[dict]]:
        """Fill Greenhouse form."""
        filled = []
        skipped = []

        # Check for iframe
        target = page
        iframes = await page.locator("iframe").all()
        for iframe in iframes:
            src = await iframe.get_attribute("src")
            if src and "greenhouse.io" in src:
                frame = await (await iframe.element_handle()).content_frame()
                if frame:
                    target = frame
                    break

        for field_name, mapping in field_mappings.items():
            value = mapping.get("value")
            confidence = mapping.get("confidence", 0)
            source = mapping.get("source", "unknown")

            if value is None:
                skipped.append({
                    "label": field_name,
                    "reason": mapping.get("reason", "No value mapped"),
                    "confidence": confidence,
                })
                continue

            try:
                success = await self._fill_field(target, field_name, value, mapping.get("field_type", "text"))
                if success:
                    filled.append({
                        "label": field_name,
                        "value": value,
                        "confidence": confidence,
                        "source": source,
                        "fact_ids": mapping.get("fact_ids", []),
                    })
                else:
                    skipped.append({
                        "label": field_name,
                        "reason": "Field not found or not fillable",
                        "confidence": confidence,
                    })
            except Exception as e:
                skipped.append({
                    "label": field_name,
                    "reason": f"Fill error: {e}",
                    "confidence": confidence,
                })

        return filled, skipped

    async def _fill_field(self, context, field_name: str, value: str, field_type: str) -> bool:
        """Fill a single field in Greenhouse."""
        # Try multiple selectors
        selectors = [
            f'[name="{field_name}"]',
            f'[data-field-id="{field_name}"]',
            f'[id="{field_name}"]',
            f'input[name*="{field_name}"]',
        ]

        for selector in selectors:
            element = context.locator(selector).first
            if await element.count() > 0:
                try:
                    if field_type == "select":
                        await element.select_option(value)
                    elif field_type == "checkbox":
                        if value.lower() in ("true", "yes", "1"):
                            await element.check()
                        else:
                            await element.uncheck()
                    elif field_type == "radio":
                        await element.check()
                    elif field_type == "date":
                        await element.fill(value)
                    else:
                        await element.fill(value)
                    return True
                except Exception:
                    continue

        return False

    async def create_snapshot(self, page: Page, url: str) -> FormSnapshot:
        """Create Greenhouse form snapshot."""
        form_id = self._generate_form_id(page, url)
        fields = await self.detect_form(page)
        return FormSnapshot(self.portal_name, form_id, fields, url)