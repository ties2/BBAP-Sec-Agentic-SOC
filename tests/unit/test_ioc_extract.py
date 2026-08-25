from soc_triage.mcp_server.tools.ioc_extract import extract_iocs


def test_extracts_ip_url_and_hash():
    text = "beacon to 45.83.12.9 via http://evil.example.net sha256 " + "a" * 64
    iocs = extract_iocs(text)
    assert "45.83.12.9" in iocs["ipv4"]
    assert any("evil.example.net" in u for u in iocs["url"])
    assert "a" * 64 in iocs["sha256"]


def test_deduplicates():
    text = "1.1.1.1 1.1.1.1 1.1.1.1"
    assert extract_iocs(text)["ipv4"] == ["1.1.1.1"]
