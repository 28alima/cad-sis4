"""Unit tests run by the pipeline before anything is deployed."""
import json, os, sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import validate_order, charge_payment, slog


def test_valid_order_passes():
    assert validate_order.check({"sku": "SKU-77", "qty": 1, "total": 20}) is None


@pytest.mark.parametrize("bad", [{"qty": 1, "total": 5}, {"sku": "A", "qty": 0, "total": 5}, {"sku": "A", "qty": 1, "total": 0}])
def test_invalid_order_rejected(bad):
    with pytest.raises(validate_order.ValidationError):
        validate_order.check(bad)


def test_payment_under_limit_is_paid():
    assert charge_payment.charge("o-1", 20)["status"] == "PAID"


def test_payment_over_limit_is_declined():
    with pytest.raises(charge_payment.PaymentDeclined):
        charge_payment.charge("o-1", 5000)


def test_log_line_is_structured_json(capsys):
    slog.log("INFO", "order accepted", orderId="o-1", durationMs=12.5)
    line = json.loads(capsys.readouterr().out)
    assert line["level"] == "INFO" and line["msg"] == "order accepted" and line["orderId"] == "o-1"
    assert line["service"] == "orders-api"


def test_debug_is_hidden_at_info_level(capsys):
    slog.log("DEBUG", "noise")
    assert capsys.readouterr().out == ""
