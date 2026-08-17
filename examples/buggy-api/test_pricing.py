from pricing import apply_discount


def test_twenty_percent_off():
    assert apply_discount(100, 20) == 80


def test_zero_percent():
    assert apply_discount(50, 0) == 50


def test_full_discount():
    assert apply_discount(40, 100) == 0
