import json, os, time, uuid, boto3
from datetime import datetime, timezone
from botocore.exceptions import ClientError
from slog import log, ms_since

# INIT: clients are created once per execution environment
ddb = boto3.client("dynamodb")
sfn = boto3.client("stepfunctions")
TABLE = os.environ["TABLE_NAME"]
STATE_MACHINE = os.environ["STATE_MACHINE_ARN"]
ROUTE = "POST /api/orders"
RELEASE = "sis4-canary-test"


def resp(code, body):
    return {"statusCode": code, "headers": {"Content-Type": "application/json"}, "body": json.dumps(body)}


def emf(name, order_id):
    # Embedded Metric Format: CloudWatch turns this log line into a custom metric (namespace CAD/Orders)
    print(json.dumps({
        "_aws": {"Timestamp": int(time.time() * 1000), "CloudWatchMetrics": [{
            "Namespace": "CAD/Orders", "Dimensions": [["Service"]],
            "Metrics": [{"Name": name, "Unit": "Count"}]}]},
        "Service": "orders-api", name: 1, "orderId": order_id}))


def handler(event, context):
    t0 = time.perf_counter()
    rid = context.aws_request_id
    try:
        return create(event, rid, t0)
    except Exception as e:
        log("ERROR", "unhandled error", route=ROUTE, requestId=rid, errorType=type(e).__name__,
            error=str(e)[:200], durationMs=ms_since(t0))
        raise


def create(event, rid, t0):
    # POST /api/orders  body: {"customerId":"c42","sku":"SKU-77","qty":2,"total":48}
    try:
        body = json.loads(event.get("body") or "{}")
        qty = int(body.get("qty", 0))
        total = float(body.get("total", 0))
    except (ValueError, TypeError):
        log("WARN", "bad request", route=ROUTE, requestId=rid, errorType="BadRequest", status=400, durationMs=ms_since(t0))
        return resp(400, {"error": "body must be JSON with numeric qty and total"})

    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    order_id = headers.get("idempotency-key") or "o-" + uuid.uuid4().hex[:8]
    now = datetime.now(timezone.utc).isoformat()
    sku = str(body.get("sku", ""))
    customer = str(body.get("customerId", ""))

    try:
        # Idempotency: the order is written only if this orderId does not exist yet
        ddb.put_item(
            TableName=TABLE,
            Item={
                "PK": {"S": f"ORDER#{order_id}"}, "SK": {"S": "META"},
                "status": {"S": "PENDING"}, "customerId": {"S": customer},
                "sku": {"S": sku}, "qty": {"N": str(qty)}, "total": {"N": str(total)},
                "createdAt": {"S": now},
                "GSI1PK": {"S": "STATUS#PENDING"}, "GSI1SK": {"S": f"{now}#{order_id}"},
            },
            ConditionExpression="attribute_not_exists(PK)",
        )
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            emf("DuplicateOrders", order_id)
            log("INFO", "duplicate request", route=ROUTE, requestId=rid, orderId=order_id,
                correlationId=order_id, status=200, durationMs=ms_since(t0))
            return resp(200, {"orderId": order_id, "duplicate": True})
        raise

    # Hand the long-running work to Step Functions and answer immediately (202)
    sfn.start_execution(
        stateMachineArn=STATE_MACHINE, name=order_id,
        input=json.dumps({"orderId": order_id, "customerId": customer, "sku": sku, "qty": qty, "total": total}),
    )
    emf("OrdersCreated", order_id)
    log("INFO", "order accepted", route=ROUTE, requestId=rid, orderId=order_id, correlationId=order_id,
        sku=sku, qty=qty, release=RELEASE, status=202, durationMs=ms_since(t0))
    return resp(202, {"orderId": order_id, "status": "PENDING"})
