from slog import log

CARD_LIMIT = 1000


class PaymentDeclined(Exception):
    pass


def charge(order_id, total):
    # Simulated payment provider: amounts above the limit are declined (business error, not retried)
    if total > CARD_LIMIT:
        raise PaymentDeclined(f"amount {total} is over the card limit")
    return {"status": "PAID", "paymentId": "pay-" + order_id}


def handler(event, context):
    oid = event["orderId"]
    total = float(event["total"])
    try:
        result = charge(oid, total)
    except PaymentDeclined as e:
        log("WARN", "payment declined", route="workflow/charge", orderId=oid, correlationId=oid,
            errorType="PaymentDeclined", total=total, error=str(e))
        raise
    log("INFO", "payment ok", route="workflow/charge", orderId=oid, correlationId=oid, total=total)
    return result
