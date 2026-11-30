class ValidationError(Exception):
    pass


def handler(event, context):
    # Step 1 of the workflow: reject bad input before anything is reserved
    if not event.get("sku"):
        raise ValidationError("sku is required")
    if int(event.get("qty", 0)) <= 0:
        raise ValidationError("qty must be greater than 0")
    if float(event.get("total", 0)) <= 0:
        raise ValidationError("total must be greater than 0")
    return {"ok": True}
