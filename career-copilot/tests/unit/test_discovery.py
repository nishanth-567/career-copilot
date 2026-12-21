import json

import pytest

from career_copilot.discovery import (
    DiscoveryError,
    parse_official_feed,
    save_postings,
    validate_feed_url,
)


def test_parses_rss_and_removes_duplicate_postings():
    feed = """<?xml version="1.0"?>
    <rss><channel>
      <item>
        <title>ML Intern</title>
        <company>Example Corp</company>
        <link>https://careers.example/jobs/ml-intern</link>
        <description><![CDATA[<p>Build <b>models</b>.</p>]]></description>
      </item>
      <item>
        <title>ML Intern</title>
        <company>Example Corp</company>
        <link>https://careers.example/jobs/ml-intern</link>
        <description><![CDATA[Build models.]]></description>
      </item>
    </channel></rss>"""

    postings = parse_official_feed(feed, "https://careers.example/jobs.xml")

    assert len(postings) == 1
    assert postings[0].title == "ML Intern"
    assert postings[0].description == "Build models."


def test_parses_json_feed_and_saves_without_overwriting(tmp_path):
    feed = json.dumps({
        "items": [{
            "title": "SDE Intern",
            "url": "https://careers.example/jobs/sde",
            "author": {"name": "Example Corp"},
            "content_html": "<p>Use Python &amp; SQL.</p>",
        }]
    })
    postings = parse_official_feed(feed, "https://careers.example/feed.json")

    first = save_postings(postings, tmp_path)
    second = save_postings(postings, tmp_path)

    assert len(first) == 1
    assert second == []
    assert "Python & SQL." in first[0].read_text(encoding="utf-8")


def test_parses_namespaced_atom_feed():
    feed = """<feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <title>Data Intern</title>
        <link rel="alternate" href="https://careers.example/data-intern"/>
        <summary>Analyze datasets.</summary>
        <author><name>Example Labs</name></author>
      </entry>
    </feed>"""

    postings = parse_official_feed(feed, "https://careers.example/atom.xml")

    assert len(postings) == 1
    assert postings[0].company == "Example Labs"
    assert postings[0].description == "Analyze datasets."


@pytest.mark.parametrize(
    "url",
    [
        "http://careers.example/feed.xml",
        "https://localhost/feed.xml",
        "https://127.0.0.1/feed.xml",
        "https://user:password@careers.example/feed.xml",
    ],
)
def test_rejects_non_public_or_credentialed_feed_urls(url):
    with pytest.raises(DiscoveryError):
        validate_feed_url(url)


def test_rejects_invalid_feed_content():
    with pytest.raises(DiscoveryError, match="neither valid"):
        parse_official_feed("not a feed", "https://careers.example/feed.xml")
