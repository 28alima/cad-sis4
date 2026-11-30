from slog import log


class ValidationError(Exception):
    pass


def check(event):
    if not event.get("sku"):
        raise ValidationError("sku is required")
    if int(event.get("qty", 0)) <= 0:
        raise ValidationError("qty must be greater than 0")
    if float(event.get("total", 0)) <= 0:
        raise ValidationError("total must be greater than 0")


def handler(event, context):
    # Step 1 of the workflow: reject bad input before anything is reserved
    oid = event.get("orderId")
    try:
        check(event)
    except ValidationError as e:
        log("WARN", "validation failed", route="workflow/validate", orderId=oid, correlationId=oid,
            errorType="ValidationError", error=str(e))
        raise
    log("INFO", "order valid", route="workflow/validate", orderId=oid, correlationId=oid)
    return {"ok": True}
