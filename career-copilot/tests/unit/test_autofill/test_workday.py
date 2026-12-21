from html.parser import HTMLParser
from pathlib import Path

from career_copilot.autofill.adapters import get_adapter_for_url
from career_copilot.autofill.adapters.workday import parse_workday_fields


class _WorkdayFixtureParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = []
        self.current_select = None
        self.current_option = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "select":
            self.current_select = {
                "name": (
                    attributes.get("data-automation-id")
                    or attributes.get("name")
                    or attributes.get("id")
                ),
                "label": (
                    attributes.get("aria-label")
                    or attributes.get("data-automation-id")
                    or attributes.get("name", "")
                ),
                "field_type": "select",
                "required": "required" in attributes,
                "options": [],
                "visible": True,
                "disabled": "disabled" in attributes,
            }
        elif tag == "option" and self.current_select is not None:
            self.current_option = {"text": ""}
        elif tag == "input":
            field_type = attributes.get("type", "text")
            self.fields.append({
                "name": (
                    attributes.get("data-automation-id")
                    or attributes.get("name")
                    or attributes.get("id")
                ),
                "label": (
                    attributes.get("aria-label")
                    or attributes.get("data-automation-id")
                    or attributes.get("name", "")
                ),
                "field_type": field_type,
                "required": "required" in attributes,
                "visible": field_type != "hidden",
                "disabled": "disabled" in attributes,
            })

    def handle_data(self, data):
        if self.current_option is not None:
            self.current_option["text"] += data

    def handle_endtag(self, tag):
        if tag == "option" and self.current_option is not None and self.current_select is not None:
            self.current_select["options"].append(self.current_option["text"].strip())
            self.current_option = None
        elif tag == "select" and self.current_select is not None:
            self.fields.append(self.current_select)
            self.current_select = None


def test_workday_adapter_parses_synthetic_html_fixture():
    fixture_path = Path(__file__).parents[2] / "fixtures" / "workday_application.html"
    parser = _WorkdayFixtureParser()
    parser.feed(fixture_path.read_text(encoding="utf-8"))

    fields = parse_workday_fields(parser.fields)

    assert [field.name for field in fields] == ["firstName", "country", "consent"]
    assert fields[0].required is True
    assert fields[1].options == ["Select", "India"]
    assert fields[2].field_type == "checkbox"


def test_workday_field_parser_keeps_visible_normal_controls_only():
    fields = parse_workday_fields([
        {
            "name": "firstName",
            "label": "First Name",
            "field_type": "text",
            "required": True,
            "visible": True,
        },
        {
            "name": "gender",
            "label": "Gender",
            "field_type": "select",
            "options": ["Prefer not to say", "Other"],
            "visible": True,
        },
        {"name": "hidden", "label": "Hidden", "field_type": "text", "visible": False},
        {"name": "submit", "label": "Submit", "field_type": "submit", "visible": True},
        {"name": "", "label": "No stable identifier", "field_type": "text", "visible": True},
    ])

    assert [field.name for field in fields] == ["firstName", "gender"]
    assert fields[0].required is True
    assert fields[1].options == ["Prefer not to say", "Other"]


def test_form_identity_is_stable_across_query_strings():
    adapter = get_adapter_for_url("https://acme.myworkdayjobs.com/job/123")

    assert adapter._generate_form_id(None, "https://acme.myworkdayjobs.com/job/123?a=1") == (
        adapter._generate_form_id(None, "https://acme.myworkdayjobs.com/job/123?a=2")
    )


def test_adapter_selection_requires_trusted_https_hosts():
    adapter = get_adapter_for_url("https://acme.myworkdayjobs.com/en-US/job/123")

    assert adapter.portal_name == "workday"
    assert get_adapter_for_url("http://acme.myworkdayjobs.com/job/123") is None
    assert get_adapter_for_url("https://evilmyworkdayjobs.com/job/123") is None
    assert get_adapter_for_url("https://evilboards.greenhouse.io/job/123") is None
