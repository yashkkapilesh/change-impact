from change_impact.textsim import Tfidf, ids_in, mentions_value, numbers_in, stem, tokens, words


def test_ids_normalised_and_ordered():
    assert ids_in("See BR-4, REQ_12 and FR-1.2; BR-4 again") == ["BR-4", "REQ-12", "FR-1.2"]


def test_words_split_code_names():
    assert words("test_refundWindow /orders/{id}") == ["test", "refund", "window", "orders", "id"]


def test_stem_and_tokens():
    assert stem("refunds") == stem("refunded") == stem("refunding") == "refund"
    assert "the" not in tokens("the refund is issued")


def test_numbers_with_units():
    assert numbers_in("within 30 days, over $500, 10% bonus, version 2") == \
        ["30 days", "$500", "10%"]
    assert numbers_in("5 business days") == ["5 business days"]


def test_mentions_value_variants():
    assert mentions_value("Enforce the 30-day return window", "30 days")
    assert mentions_value("within 30 calendar days", "30 days")
    assert not mentions_value("within 130 days", "30 days")
    assert mentions_value("a 10 percent bonus", "10%")


def test_tfidf_cosine_bounds():
    tf = Tfidf([["refund", "card"], ["label", "email"]])
    a, b = tf.vector(["refund", "card"]), tf.vector(["refund", "card"])
    assert abs(Tfidf.cosine(a, b) - 1) < 1e-9
    assert Tfidf.cosine(a, tf.vector(["label"])) == 0
