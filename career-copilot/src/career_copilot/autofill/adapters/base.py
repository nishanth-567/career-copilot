"""
Base Adapter Interface - all portal adapters implement this.
"""

import hashlib
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

from playwright.async_api import Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

# Visible controls that show an application form is actually there.
_FORM_CONTROLS = (
    'input[type="text"]:visible, input[type="email"]:visible, input[type="tel"]:visible, '
    'input:not([type]):visible, textarea:visible'
)


@dataclass
class FormField:
    """Represents a form field."""
    name: str
    label: str
    field_type: str  # text, email, select, radio, checkbox, textarea, file, date
    required: bool
    options: list[str] | None = None  # For select/radio
    placeholder: str | None = None
    value: str | None = None  # Current value if pre-filled


class BaseAdapter(ABC):
    """Base class for portal adapters."""

    portal_name: str = "base"
    base_domains: list[str] = []

    @abstractmethod
    async def detect_form(self, page: Page) -> list[FormField]:
        """Detect and extract form fields from the page."""
        pass

    @abstractmethod
    async def fill_form(
        self,
        page: Page,
        field_mappings: dict[str, dict[str, Any]],
    ) -> tuple[list[dict], list[dict]]:
        """
        Fill form fields based on mappings.

        Returns: (filled_fields, skipped_fields)
        """
        pass

    @abstractmethod
    async def create_snapshot(self, page: Page, url: str) -> 'FormSnapshot':
        """Create a form structure snapshot for drift detection."""
        pass

    async def upload_file(self, page: Page, field_name: str, file_path: str) -> bool:
        """Upload a file (resume, etc.). Override in subclasses if needed."""
        try:
            file_input = page.locator(f'input[name="{field_name}"][type="file"]')
            if await file_input.count() > 0:
                await file_input.set_input_files(file_path)
                return True
        except Exception:
            pass
        return False

    def _generate_form_id(self, page: Page, url: str) -> str:
        """Generate a stable form identifier."""
        parsed_url = urlsplit(url)
        content = f"{parsed_url.scheme.lower()}://{parsed_url.netloc.lower()}{parsed_url.path.rstrip('/')}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    async def _extract_fields(self, page: Page) -> list[FormField]:
        """Generic field extraction - can be overridden."""
        fields = []

        # Find all form elements
        inputs = await page.locator("input, select, textarea").all()

        for element in inputs:
            try:
                name = await element.get_attribute("name") or ""
                field_type = await element.get_attribute("type") or "text"
                required = await element.get_attribute("required") is not None
                placeholder = await element.get_attribute("placeholder")

                # Get label
                label = await self._get_label_for_element(page, element, name)

                # Get options for select
                options = None
                if field_type == "select" or await element.evaluate("el => el.tagName") == "SELECT":
                    options = await element.locator("option").all_inner_texts()

                if name:
                    fields.append(FormField(
                        name=name,
                        label=label,
                        field_type=field_type,
                        required=required,
                        options=options,
                        placeholder=placeholder,
                    ))
            except Exception:
                continue

        return fields

    async def _get_label_for_element(self, page: Page, element, name: str) -> str:
        """Get label text for a form element."""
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

        # Try aria-label
        aria_label = await element.get_attribute("aria-label")
        if aria_label:
            return aria_label

        # Try placeholder
        placeholder = await element.get_attribute("placeholder")
        if placeholder:
            return placeholder

        return name


async def detect_application_challenge(page: Page) -> str | None:
    """Return a handoff reason when a CAPTCHA, login gate, or site block is present."""
    challenge_selectors = (
        'iframe[src*="captcha" i], iframe[title*="captcha" i], '
        '[class*="captcha" i], [id*="captcha" i], [data-sitekey]'
    )
    # A widget beside a usable form only guards submission; hand off when it blocks the form.
    if await page.locator(challenge_selectors).count():
        try:
            await page.wait_for_selector(_FORM_CONTROLS, timeout=5000)
        except PlaywrightTimeoutError:
            return "CAPTCHA blocks the form; solve it yourself. Career Copilot did not interact with it."

    password_present = await page.locator('input[type="password"]').count()
    application_form_present = await page.locator(
        'form, [data-automation-id="applyFlow"], [data-automation-id="applyForm"]'
    ).count()
    if password_present and not application_form_present:
        return "Login challenge detected; sign in manually before using autofill."

    body_text = (await page.locator("body").inner_text()).lower()
    block_phrases = (
        "access denied",
        "unusual traffic",
        "automated requests",
        "temporarily blocked",
        "request has been blocked",
        "too many requests",
    )
    if any(phrase in body_text for phrase in block_phrases):
        return "Site-level block detected; resolve it manually. Career Copilot stopped."
    return None


class FormSnapshot:
    """Form structure snapshot for drift detection."""

    def __init__(
        self,
        portal: str,
        form_id: str,
        fields: list[FormField],
        url: str,
    ):
        import uuid
        self.id = f"snap_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        self.portal = portal
        self.form_id = form_id
        self.fields = [self._field_to_dict(f) for f in fields]
        self.captured_at = datetime.utcnow()
        self.url = url
        self.page_hash = self._compute_hash()

    def _field_to_dict(self, field: FormField) -> dict:
        return {
            "name": field.name,
            "label": field.label,
            "type": field.field_type,
            "required": field.required,
            "options": field.options,
            "placeholder": field.placeholder,
        }

    def _compute_hash(self) -> str:
        """Compute hash of form structure."""
        content = json.dumps(self.fields, sort_keys=True)
        return hashlib.sha256(content.encode()).hexdigest()[:16]
