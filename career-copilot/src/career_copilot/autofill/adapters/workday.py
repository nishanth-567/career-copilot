"""Best-effort Workday adapter for the currently visible application step."""

from typing import Any

from playwright.async_api import Page

from .base import BaseAdapter, FormField, FormSnapshot, detect_application_challenge

_FIELD_SELECTOR = "input:not([type='hidden']), select, textarea"
_FIELD_DETAILS_SCRIPT = """elements => elements.map(element => {
  const id = element.getAttribute("data-automation-id") || "";
  const name = element.getAttribute("name") || "";
  const elementId = element.id || "";
  const labelElement = element.labels && element.labels[0];
  const parentLabel = element.closest("label");
  const label = (labelElement && labelElement.innerText)
    || (parentLabel && parentLabel.innerText)
    || element.getAttribute("aria-label")
    || element.getAttribute("placeholder")
    || id || name || elementId;
  const tag = element.tagName.toLowerCase();
  return {
    name: id || name || elementId,
    label: label.trim(),
    field_type: tag === "select" ? "select" : (element.getAttribute("type") || tag),
    required: element.required || element.getAttribute("aria-required") === "true",
    options: tag === "select" ? Array.from(element.options).map(option => option.text.trim()) : null,
    placeholder: element.getAttribute("placeholder"),
    visible: !!(element.offsetWidth || element.offsetHeight || element.getClientRects().length),
    disabled: element.disabled,
    read_only: element.readOnly
  };
})"""
_FILL_FIELD_SCRIPT = """(elements, target) => {
  const element = elements.find(candidate =>
    (candidate.getAttribute("data-automation-id") || "") === target.name
    || (candidate.getAttribute("name") || "") === target.name
    || candidate.id === target.name
  );
  if (!element || element.disabled || element.readOnly) return false;
  const type = (element.getAttribute("type") || "").toLowerCase();
  if (["checkbox", "radio", "file", "password", "submit", "button"].includes(type)) return false;
  if (element.tagName === "SELECT") {
    const option = Array.from(element.options).find(candidate =>
      candidate.value === target.value || candidate.text.trim() === target.value
    );
    if (!option) return false;
    element.value = option.value;
  } else {
    const setter = Object.getOwnPropertyDescriptor(
      element.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype,
      "value"
    ).set;
    setter.call(element, target.value);
  }
  element.dispatchEvent(new Event("input", { bubbles: true }));
  element.dispatchEvent(new Event("change", { bubbles: true }));
  return true;
}"""


def parse_workday_fields(elements: list[dict[str, Any]]) -> list[FormField]:
    """Convert visible controls from a Workday page into safe field descriptors."""
    fields = []
    for element in elements:
        if not element.get("visible", True) or element.get("disabled"):
            continue
        name = str(element.get("name") or "").strip()
        if not name:
            continue
        field_type = str(element.get("field_type") or "text").lower()
        if field_type in {"button", "submit", "reset", "password", "hidden"}:
            continue
        options = element.get("options")
        fields.append(
            FormField(
                name=name,
                label=str(element.get("label") or name).strip(),
                field_type=field_type,
                required=bool(element.get("required")),
                options=[str(option) for option in options] if options else None,
                placeholder=element.get("placeholder"),
            )
        )
    return fields


class WorkdayAdapter(BaseAdapter):
    """Fills only ordinary fields in the current Workday step; never advances or submits."""

    portal_name = "workday"
    base_domains = ["myworkdayjobs.com", "workday.com"]

    async def detect_form(self, page: Page) -> list[FormField]:
        """Inspect the visible step, including dynamically rendered Workday controls."""
        await page.wait_for_selector(_FIELD_SELECTOR, timeout=15000)
        details = await page.locator(_FIELD_SELECTOR).evaluate_all(_FIELD_DETAILS_SCRIPT)
        return parse_workday_fields(details)

    async def fill_form(
        self,
        page: Page,
        field_mappings: dict[str, dict[str, Any]],
    ) -> tuple[list[dict], list[dict]]:
        """Fill mapped text/select controls and report every skipped field."""
        filled = []
        skipped = []

        for field_name, mapping in field_mappings.items():
            challenge_reason = await detect_application_challenge(page)
            if challenge_reason:
                skipped.append({
                    "label": field_name,
                    "reason": challenge_reason,
                    "confidence": 0.0,
                })
                break

            value = mapping.get("value")
            confidence = mapping.get("confidence", 0.0)
            field_type = str(mapping.get("field_type", "text")).lower()
            if value is None:
                skipped.append({
                    "label": field_name,
                    "reason": mapping.get("reason", "No verified profile value"),
                    "confidence": confidence,
                })
                continue
            if field_type in {"checkbox", "radio", "file", "password", "button", "submit"}:
                skipped.append({
                    "label": field_name,
                    "reason": f"Field type '{field_type}' requires manual review",
                    "confidence": confidence,
                })
                continue

            success = await page.locator(_FIELD_SELECTOR).evaluate_all(
                _FILL_FIELD_SCRIPT,
                {"name": field_name, "value": str(value)},
            )
            if success:
                filled.append({
                    "label": field_name,
                    "value": value,
                    "confidence": confidence,
                    "source": mapping.get("source", "unknown"),
                    "fact_ids": mapping.get("fact_ids", []),
                })
            else:
                skipped.append({
                    "label": field_name,
                    "reason": "Field not found, not fillable, or option did not match exactly",
                    "confidence": confidence,
                })
        return filled, skipped

    async def create_snapshot(self, page: Page, url: str) -> FormSnapshot:
        """Snapshot the current step for drift checks."""
        fields = await self.detect_form(page)
        form_id = self._generate_form_id(page, url)
        return FormSnapshot(self.portal_name, form_id, fields, url)
