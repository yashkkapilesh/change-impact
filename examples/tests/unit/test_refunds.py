"""Unit tests for the refund calculator."""


def test_refund_full_order_amount():
    # A full return refunds the item total to the original payment method.
    ...


def test_shipping_fee_refunded_when_damaged():
    # BR-6: the shipping fee comes back only for damaged or wrong items.
    ...


def test_store_credit_bonus_is_ten_percent():
    ...


def test_daily_refund_export_groups_by_payment_method():
    ...
