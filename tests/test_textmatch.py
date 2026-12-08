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


def test_negates_needs_a_denial_about_the_topic():
    from evalharness.textmatch import negates
    assert negates("Quillbase does not accept PayPal.", "paypal")
    assert negates("No, you don't need one.", "credit card")              # plain "no" opener
    assert negates("Unfortunately, no. Cards only.", "paypal")
    # Loose old behaviour: any "not" anywhere passed. Now the denial must be about the topic...
    assert not negates("We accept PayPal. Cards are not required.", "paypal")
    # ...and an answer that opens with "yes" is never a denial.
    assert not negates("Yes, PayPal works, it's not a problem.", "paypal")
    assert not negates("PayPal is accepted at checkout.", "paypal")


def test_matches_any_mixes_phrases_and_denials():
    from evalharness.textmatch import matches_any
    alts = ["no:offline", "need an internet connection"]
    assert matches_any("Free plan users need an internet connection.", alts)
    assert matches_any("Offline mode isn't available on Free.", alts)
    assert not matches_any("Yes, offline works on Free; you do not need Wi-Fi.", alts)
