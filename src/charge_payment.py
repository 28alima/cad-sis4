class PaymentDeclined(Exception):
    pass


def handler(event, context):
    # Simulated payment provider: amounts above 1000 are declined (business error, not retried)
    total = float(event["total"])
    if total > 1000:
        raise PaymentDeclined(f"amount {total} is over the card limit")
    return {"status": "PAID", "paymentId": "pay-" + event["orderId"]}
