"""Autofill against local sample forms in a real browser."""

from unittest.mock import AsyncMock

import numpy as np
import pytest
from playwright.async_api import async_playwright

from career_copilot.autofill import engine as engine_module
from career_copilot.autofill.adapters.ashby import AshbyAdapter
from career_copilot.autofill.adapters.base import detect_application_challenge
from career_copilot.autofill.adapters.greenhouse import GreenhouseAdapter
from career_copilot.autofill.adapters.lever import LeverAdapter
from career_copilot.autofill.adapters.workday import WorkdayAdapter

CAPTCHA = (
    '<div class="g-recaptcha" data-sitekey="x">'
    '<textarea name="g-recaptcha-response" style="display:none"></textarea></div>'
)
FORM = (
    '<form><label for="first_name">First Name</label>'
    '<input id="first_name" name="first_name" type="text">' + CAPTCHA + "</form>"
)


@pytest.fixture
async def browser():
    async with async_playwright() as playwright:
        try:
            instance = await playwright.chromium.launch()
        except Exception:
            try:
                instance = await playwright.chromium.launch(channel="chrome")
            except Exception:
                pytest.skip("No Chromium or Chrome available")
        yield instance
        await instance.close()


@pytest.mark.parametrize(
    "adapter_class", [GreenhouseAdapter, LeverAdapter, AshbyAdapter, WorkdayAdapter]
)
async def test_form_with_captcha_widget_is_filled(browser, adapter_class):
    page = await browser.new_page()
    await page.set_content(FORM)
    adapter = adapter_class()
    await adapter.detect_form(page)

    filled, _ = await adapter.fill_form(
        page, {"first_name": {"value": "Asha", "confidence": 1.0, "field_type": "text"}}
    )

    assert [item["label"] for item in filled] == ["first_name"]
    assert await page.input_value("#first_name") == "Asha"


async def test_greenhouse_form_inside_iframe_is_filled(browser):
    page = await browser.new_page()

    async def serve(route):
        body = (
            FORM
            if "greenhouse.io" in route.request.url
            else '<iframe src="https://boards.greenhouse.io/embed"></iframe>'
        )
        await route.fulfill(body=body, content_type="text/html")

    await page.route("**/*", serve)
    await page.goto("https://careers.example.test/job")
    adapter = GreenhouseAdapter()

    assert "first_name" in [field.name for field in await adapter.detect_form(page)]
    filled, _ = await adapter.fill_form(
        page, {"first_name": {"value": "Asha", "confidence": 1.0, "field_type": "text"}}
    )
    assert len(filled) == 1


@pytest.mark.parametrize(
    "html, expected",
    [
        (FORM, None),
        (CAPTCHA, "CAPTCHA"),
        ("<p>Access denied</p>", "block"),
    ],
)
async def test_challenge_detection(browser, html, expected):
    page = await browser.new_page()
    await page.set_content(html)

    reason = await detect_application_challenge(page)

    assert reason is None if expected is None else expected in reason


@pytest.mark.parametrize("headless, pauses", [(False, 1), (True, 0)])
async def test_engine_fills_and_waits_only_with_visible_browser(
    browser, monkeypatch, tmp_path, headless, pauses
):
    engine = engine_module.AutofillEngine()
    engine._browser = browser
    monkeypatch.setattr(engine.config.autofill, "headless", headless)
    monkeypatch.setattr(engine.config.autofill, "screenshot_on_fill", False)
    monkeypatch.setattr(engine.drift_detector, "check_drift", lambda *a: {"significant_change": False})
    monkeypatch.setattr(engine.snapshot_store, "save_snapshot", lambda *a: None)
    engine.mapper._embedder = type(
        "Stub", (), {"encode": lambda self, texts, **kw: np.zeros((len(texts), 2))}
    )()
    wait = AsyncMock()
    monkeypatch.setattr(engine, "_wait_for_user", wait)
    sample = tmp_path / "form.html"
    sample.write_text(FORM, encoding="utf-8")

    run = await engine.run_autofill(
        LeverAdapter(), sample.as_uri(), {"first_name": "Asha"}, "job-1"
    )

    assert [item["label"] for item in run.fields_filled] == ["first_name"]
    assert wait.await_count == pauses
