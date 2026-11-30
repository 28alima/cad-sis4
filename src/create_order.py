import json, os, time, uuid, boto3
from datetime import datetime, timezone
from botocore.exceptions import ClientError

# INIT: clients are created once per execution environment
ddb = boto3.client("dynamodb")
sfn = boto3.client("stepfunctions")
TABLE = os.environ["TABLE_NAME"]
STATE_MACHINE = os.environ["STATE_MACHINE_ARN"]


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
    # POST /api/orders  body: {"customerId":"c42","sku":"SKU-77","qty":2,"total":48}
    try:
        body = json.loads(event.get("body") or "{}")
        qty = int(body.get("qty", 0))
        total = float(body.get("total", 0))
    except (ValueError, TypeError):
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
            print(json.dumps({"msg": "duplicate request", "orderId": order_id}))
            emf("DuplicateOrders", order_id)
            return resp(200, {"orderId": order_id, "duplicate": True})
        raise

    # Hand the long-running work to Step Functions and answer immediately (202)
    sfn.start_execution(
        stateMachineArn=STATE_MACHINE, name=order_id,
        input=json.dumps({"orderId": order_id, "customerId": customer, "sku": sku, "qty": qty, "total": total}),
    )
    emf("OrdersCreated", order_id)
    print(json.dumps({"msg": "order accepted", "orderId": order_id, "request_id": context.aws_request_id}))
    return resp(202, {"orderId": order_id, "status": "PENDING"})
