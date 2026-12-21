"""
Lever Adapter - low to medium difficulty, similar structure to Greenhouse.
"""

from typing import Any
from playwright.async_api import Page
from .base import BaseAdapter, FormField, FormSnapshot


class LeverAdapter(BaseAdapter):
    """Lever job board adapter."""

    portal_name = "lever"
    base_domains = ["lever.co", "jobs.lever.co"]

    async def detect_form(self, page: Page) -> list[FormField]:
        """Detect Lever form fields."""
        fields = []

        # Wait for form
        await page.wait_for_selector("form, [data-qa]", timeout=10000)

        # Lever uses data-qa attributes
        elements = await page.locator(
            'input:not([type="hidden"]), select, textarea, '
            '[data-qa*="field"], [data-qa*="input"], [data-qa*="select"]'
        ).all()

        for element in elements:
            try:
                name = await element.get_attribute("name") or ""
                data_qa = await element.get_attribute("data-qa") or ""
                field_type = await element.get_attribute("type") or "text"
                required = await element.get_attribute("required") is not None
                placeholder = await element.get_attribute("placeholder")

                # Use data-qa as field identifier
                field_id = data_qa or name

                # Get label
                label = await self._get_lever_label(page, element, field_id)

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

    async def _get_lever_label(self, page: Page, element, field_id: str) -> str:
        """Get label for Lever field."""
        # Try data-qa label
        label_qa = await element.get_attribute("data-qa-label")
        if label_qa:
            return label_qa

        # Try associated label
        element_id = await element.get_attribute("id")
        if element_id:
            label = page.locator(f'label[for="{element_id}"]').first
            if await label.count() > 0:
                return (await label.inner_text()).strip()

        # Try parent label
        parent_label = element.locator("xpath=ancestor::label").first
        if await parent_label.count() > 0:
            return (await parent_label.inner_text()).strip()

        # Try preceding sibling label
        prev_label = element.locator("xpath=preceding-sibling::label[1]").first
        if await prev_label.count() > 0:
            return (await prev_label.inner_text()).strip()

        return field_id.replace("-", " ").replace("_", " ").title()

    async def fill_form(
        self,
        page: Page,
        field_mappings: dict[str, dict[str, Any]],
    ) -> tuple[list[dict], list[dict]]:
        """Fill Lever form."""
        filled = []
        skipped = []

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
                # Find element by data-qa or name
                selectors = [
                    f'[data-qa="{field_name}"]',
                    f'[name="{field_name}"]',
                    f'[id="{field_name}"]',
                ]

                element = None
                for selector in selectors:
                    el = page.locator(selector).first
                    if await el.count() > 0:
                        element = el
                        break

                if not element:
                    skipped.append({
                        "label": field_name,
                        "reason": "Field not found",
                        "confidence": confidence,
                    })
                    continue

                field_type = mapping.get("field_type", "text")
                success = await self._fill_element(element, value, field_type)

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
                        "reason": "Fill failed",
                        "confidence": confidence,
                    })

            except Exception as e:
                skipped.append({
                    "label": field_name,
                    "reason": f"Fill error: {e}",
                    "confidence": confidence,
                })

        return filled, skipped

    async def _fill_element(self, element, value: str, field_type: str) -> bool:
        """Fill a single element."""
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
            return False

    async def create_snapshot(self, page: Page, url: str) -> FormSnapshot:
        """Create Lever form snapshot."""
        form_id = self._generate_form_id(page, url)
        fields = await self.detect_form(page)
        return FormSnapshot(self.portal_name, form_id, fields, url)