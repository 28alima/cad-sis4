import json, os, boto3

ddb = boto3.client("dynamodb")
TABLE = os.environ["TABLE_NAME"]


def resp(code, body):
    return {"statusCode": code, "headers": {"Content-Type": "application/json"}, "body": json.dumps(body)}


def handler(event, context):
    # GET /api/orders/{id}  -> one GetItem by key, no Scan
    order_id = event["pathParameters"]["id"]
    r = ddb.get_item(TableName=TABLE, Key={"PK": {"S": f"ORDER#{order_id}"}, "SK": {"S": "META"}})
    item = r.get("Item")
    if not item:
        return resp(404, {"error": "order not found", "orderId": order_id})
    return resp(200, {
        "orderId": order_id, "status": item["status"]["S"], "sku": item["sku"]["S"],
        "qty": int(item["qty"]["N"]), "total": float(item["total"]["N"]), "createdAt": item["createdAt"]["S"],
    })
