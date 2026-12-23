"""Contact details flow from profile.yaml to the form."""

import pytest

from career_copilot.autofill.adapters.base import FormField
from career_copilot.autofill.mapper import FieldMapper
from career_copilot.cli import _profile_to_autofill_data
from career_copilot.models import Profile

PERSONAL = {"first_name": "Asha", "last_name": "Rao", "email": "asha@example.com", "phone": 9876543210}


def _data(**personal):
    profile = Profile(
        personal=personal, graduation_year=2028, graduation_month=5, degree_branch="CSE"
    )
    return _profile_to_autofill_data(profile)


def _map(label, field_type="text"):
    field = FormField(name="f", label=label, field_type=field_type, required=False)
    return FieldMapper().map_fields([field], _data(**PERSONAL))["f"]["value"]


@pytest.mark.parametrize(
    "label, expected",
    [
        ("First Name *", "Asha"),
        ("Last Name", "Rao"),
        ("Full name\u2731", "Asha Rao"),
        ("Name", "Asha Rao"),
        ("Email", "asha@example.com"),
        ("Phone", "9876543210"),
    ],
)
def test_own_contact_fields_are_mapped(label, expected):
    assert _map(label) == expected


@pytest.mark.parametrize(
    "label",
    ["Emergency contact phone", "Referrer email", "Reference name", "Manager email", "Middle name"],
)
def test_other_peoples_fields_are_left_blank(label):
    assert _map(label) is None


def test_profile_without_contact_details_adds_none():
    assert not {"first_name", "last_name", "full_name", "email", "phone"} & _data().keys()
