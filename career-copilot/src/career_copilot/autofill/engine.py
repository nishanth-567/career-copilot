"""
Shared Autofill Engine - orchestrates field mapping, filling, and drift detection.
"""

import asyncio
import contextlib
import uuid
from datetime import datetime
from typing import Any

from playwright.async_api import Browser, async_playwright

from ..config import get_config
from ..ledger import FormSnapshotStore
from ..models import AutofillRun
from .adapters.base import BaseAdapter, detect_application_challenge
from .answer_bank import AnswerBank
from .drift import DriftDetector
from .mapper import FieldMapper


class AutofillEngine:
    """Main autofill engine coordinating adapters, mapping, and filling."""

    def __init__(self):
        self.config = get_config()
        self.mapper = FieldMapper()
        self.snapshot_store = FormSnapshotStore()
        self.drift_detector = DriftDetector(snapshot_store=self.snapshot_store)
        self.answer_bank = AnswerBank()
        self._browser: Browser | None = None
        self._playwright = None

    async def start_browser(self) -> None:
        """Start Playwright browser."""
        if self._browser is None:
            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(
                headless=self.config.autofill.headless,
                slow_mo=self.config.autofill.slow_mo_ms,
            )

    async def close_browser(self) -> None:
        """Close browser."""
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None

    async def run_autofill(
        self,
        adapter: BaseAdapter,
        job_url: str,
        profile_data: dict[str, Any],
        job_id: str,
        dry_run: bool = True,
    ) -> AutofillRun:
        """
        Run autofill for a job application.

        Args:
            adapter: Portal-specific adapter.
            job_url: URL of the job application form.
            profile_data: User profile data for filling.
            job_id: Internal job ID.
            dry_run: If True, fill but don't submit (default: True).

        Returns:
            AutofillRun with results.
        """
        await self.start_browser()

        run_id = f"af_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        page = await self._browser.new_page()
        await page.set_viewport_size({
            "width": self.config.autofill.viewport_width,
            "height": self.config.autofill.viewport_height,
        })

        try:
            # Navigate to job page
            await page.goto(job_url, timeout=self.config.autofill.navigation_timeout_ms)

            challenge_reason = await detect_application_challenge(page)
            if challenge_reason and not self.config.autofill.headless:
                await self._wait_for_user(f"{challenge_reason} Then press Enter here: ")
                challenge_reason = await detect_application_challenge(page)
            if challenge_reason:
                return AutofillRun(
                    id=run_id,
                    job_id=job_id,
                    portal=adapter.portal_name,
                    fields_filled=[],
                    fields_skipped=[{"reason": challenge_reason, "label": "MANUAL_HANDOFF"}],
                    confidence=0.0,
                    screenshot_path=None,
                    approved=False,
                    ledger_ids=[],
                )

            # Detect portal and get form fields
            form_fields = await adapter.detect_form(page)

            # Compare before replacing the baseline, so a changed form cannot erase its own warning.
            snapshot = await adapter.create_snapshot(page, job_url)

            # Check for drift
            drift_result = self.drift_detector.check_drift(adapter.portal_name, snapshot)
            if drift_result["significant_change"]:
                return AutofillRun(
                    id=run_id,
                    job_id=job_id,
                    portal=adapter.portal_name,
                    fields_filled=[],
                    fields_skipped=[{"reason": f"Drift detected: {drift_result}", "label": "FORM_DRIFT"}],
                    confidence=0.0,
                    screenshot_path=None,
                    approved=False,
                    ledger_ids=[],
                )

            self.snapshot_store.save_snapshot(snapshot)

            # Map fields to profile values
            field_mappings = self.mapper.map_fields(form_fields, profile_data)

            # Fill form
            filled, skipped = await adapter.fill_form(page, field_mappings)

            # Take screenshot
            screenshot_path = None
            if self.config.autofill.screenshot_on_fill:
                screenshot_path = f"screenshots/{run_id}.png"
                await page.screenshot(path=screenshot_path, full_page=True)

            # Calculate overall confidence
            confidence = self._calculate_confidence(filled, skipped)

            # Create run record
            run = AutofillRun(
                id=run_id,
                job_id=job_id,
                portal=adapter.portal_name,
                fields_filled=filled,
                fields_skipped=skipped,
                confidence=confidence,
                screenshot_path=screenshot_path,
                approved=False,  # User must approve
                ledger_ids=[],  # Filled by caller after Truth Guard
            )

            # Keep the page open so the user can solve any CAPTCHA, review and submit.
            if not self.config.autofill.headless:
                await self._wait_for_user(
                    "Fields filled. Solve any CAPTCHA, review and submit in the browser, "
                    "then press Enter here to close it: "
                )

            if not dry_run:
                # In dry_run mode (default), we stop here
                # If not dry_run, would submit - but we NEVER auto-submit
                pass

            return run

        except Exception as e:
            if self.config.autofill.screenshot_on_error:
                screenshot_path = f"screenshots/{run_id}_error.png"
                await page.screenshot(path=screenshot_path, full_page=True)
            raise
        finally:
            await page.close()

    async def _wait_for_user(self, prompt: str) -> None:
        """Block until the user presses Enter; continue if there is no terminal input."""
        with contextlib.suppress(EOFError):
            await asyncio.to_thread(input, prompt)

    def _calculate_confidence(self, filled: list[dict], skipped: list[dict]) -> float:
        """Calculate overall confidence score."""
        total = len(filled) + len(skipped)
        if total == 0:
            return 0.0

        filled_confidence = sum(f.get("confidence", 0) for f in filled)
        return filled_confidence / total


# Sync wrapper for CLI
def run_autofill_sync(
    adapter: BaseAdapter,
    job_url: str,
    profile_data: dict[str, Any],
    job_id: str,
    dry_run: bool = True,
) -> AutofillRun:
    """Synchronous wrapper for autofill."""
    engine = AutofillEngine()

    async def run_and_close() -> AutofillRun:
        try:
            return await engine.run_autofill(adapter, job_url, profile_data, job_id, dry_run)
        finally:
            await engine.close_browser()

    return asyncio.run(run_and_close())
