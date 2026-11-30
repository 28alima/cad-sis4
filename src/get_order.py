import json, os, time, boto3
from slog import log, ms_since

ddb = boto3.client("dynamodb")
TABLE = os.environ["TABLE_NAME"]
ROUTE = "GET /api/orders/{id}"


def resp(code, body):
    return {"statusCode": code, "headers": {"Content-Type": "application/json"}, "body": json.dumps(body)}


def handler(event, context):
    # GET /api/orders/{id}  -> one GetItem by key, no Scan
    t0 = time.perf_counter()
    order_id = event["pathParameters"]["id"]
    r = ddb.get_item(TableName=TABLE, Key={"PK": {"S": f"ORDER#{order_id}"}, "SK": {"S": "META"}})
    item = r.get("Item")
    if not item:
        log("WARN", "order not found", route=ROUTE, requestId=context.aws_request_id, orderId=order_id,
            correlationId=order_id, errorType="NotFound", status=404, durationMs=ms_since(t0))
        return resp(404, {"error": "order not found", "orderId": order_id})
    log("INFO", "order read", route=ROUTE, requestId=context.aws_request_id, orderId=order_id,
        correlationId=order_id, status=200, durationMs=ms_since(t0))
    return resp(200, {
        "orderId": order_id, "status": item["status"]["S"], "sku": item["sku"]["S"],
        "qty": int(item["qty"]["N"]), "total": float(item["total"]["N"]), "createdAt": item["createdAt"]["S"],
    })
