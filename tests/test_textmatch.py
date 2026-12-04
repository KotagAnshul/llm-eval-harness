from evalharness.textmatch import contains_phrase, matches_any, normalize


def test_normalize_handles_case_dashes_and_thousands():
    assert normalize("  AES–256  and 1,000 RPM ") == "aes-256 and 1000 rpm"


def test_numbers_respect_boundaries():
    assert contains_phrase("about 3 seats", "3")
    assert not contains_phrase("30 days", "3")
    assert not contains_phrase("version 2.3", "3")
    assert not contains_phrase("99.9%", "99")


def test_currency_and_percent():
    assert contains_phrase("It costs $8 per user.", "$8")
    assert not contains_phrase("It costs $80.", "$8")
    assert contains_phrase("We commit to 99.9% uptime", "99.9%")


def test_words_respect_boundaries():
    assert contains_phrase("No, we don't.", "no")
    assert not contains_phrase("Your notes are safe", "no")


def test_matches_any():
    assert matches_any("Type 2 report", ["type ii", "type 2"])
    assert not matches_any("", ["x"])


def test_stemming_handles_plurals_without_mangling():
    from evalharness.textmatch import content_tokens

    assert content_tokens("notes classes searches seats pricing provided access") == [
        "note", "class", "search", "seat", "pric", "provid", "access"]
