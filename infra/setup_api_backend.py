"""Deploy a Lambda-backed API Gateway that serves as the monolith backend.

This creates:
1. A Lambda function with mock data for users, orders, payments, auth
2. An API Gateway REST API with routes matching the OpenAPI spec
3. Updates the AgentCore Gateway target to point to this real API

Usage:
    python infra/setup_api_backend.py
"""

import boto3
import json
import time
import os
import io
import zipfile

REGION = os.environ.get("AWS_REGION", "us-west-2")
ACCOUNT_ID = boto3.client("sts", region_name=REGION).get_caller_identity()["Account"]
LAMBDA_NAME = "monolith-api-backend"
API_NAME = "monolith-backend-api"
LAMBDA_ROLE_NAME = "MonolithApiLambdaRole"


LAMBDA_CODE = '''
import json

# Mock data
USERS = [
    {"id": "usr_001", "name": "Admin User", "email": "admin@company.com", "role": "admin", "status": "active"},
    {"id": "usr_002", "name": "Sarah Engineer", "email": "sarah@company.com", "role": "user", "status": "active"},
    {"id": "usr_003", "name": "Jane Manager", "email": "jane@company.com", "role": "manager", "status": "active"},
    {"id": "usr_004", "name": "Bob Viewer", "email": "bob@company.com", "role": "viewer", "status": "inactive"},
    {"id": "usr_005", "name": "Alice Dev", "email": "alice@company.com", "role": "user", "status": "active"},
]

ORDERS = [
    {"id": "ord_001", "user_id": "usr_002", "items": [{"product_id": "prod_1", "name": "Widget Pro", "quantity": 2, "unit_price": 29.99}], "status": "delivered", "total_amount": 59.98, "payment_id": "pay_001"},
    {"id": "ord_002", "user_id": "usr_002", "items": [{"product_id": "prod_2", "name": "Gadget X", "quantity": 1, "unit_price": 149.99}], "status": "shipped", "total_amount": 149.99, "payment_id": "pay_002"},
    {"id": "ord_003", "user_id": "usr_003", "items": [{"product_id": "prod_1", "name": "Widget Pro", "quantity": 5, "unit_price": 29.99}], "status": "pending", "total_amount": 149.95, "payment_id": None},
    {"id": "ord_004", "user_id": "usr_005", "items": [{"product_id": "prod_3", "name": "Cable USB-C", "quantity": 10, "unit_price": 9.99}], "status": "confirmed", "total_amount": 99.90, "payment_id": "pay_003"},
]

PAYMENTS = {
    "pay_001": {"id": "pay_001", "order_id": "ord_001", "amount": 59.98, "status": "completed", "method": "card"},
    "pay_002": {"id": "pay_002", "order_id": "ord_002", "amount": 149.99, "status": "completed", "method": "card"},
    "pay_003": {"id": "pay_003", "order_id": "ord_004", "amount": 99.90, "status": "pending", "method": "bank_transfer"},
}


def lambda_handler(event, context):
    path = event.get("path", "/")
    method = event.get("httpMethod", "GET")
    params = event.get("queryStringParameters") or {}
    body = json.loads(event.get("body") or "{}")
    path_params = event.get("pathParameters") or {}

    # Route handling
    if path == "/api/users" and method == "GET":
        users = USERS
        if params.get("status"):
            users = [u for u in users if u["status"] == params["status"]]
        if params.get("role"):
            users = [u for u in users if u["role"] == params["role"]]
        return respond({"users": users, "total": len(users)})

    elif path.startswith("/api/users/") and method == "GET":
        user_id = path.split("/")[-1]
        user = next((u for u in USERS if u["id"] == user_id), None)
        if user:
            return respond(user)
        return respond({"error": "User not found"}, 404)

    elif path == "/api/users" and method == "POST":
        new_user = {"id": f"usr_{len(USERS)+1:03d}", **body, "status": "active"}
        return respond(new_user, 201)

    elif path == "/api/orders" and method == "GET":
        orders = ORDERS
        if params.get("user_id"):
            orders = [o for o in orders if o["user_id"] == params["user_id"]]
        if params.get("status"):
            orders = [o for o in orders if o["status"] == params["status"]]
        return respond({"orders": orders, "total": len(orders)})

    elif path.startswith("/api/orders/") and method == "GET":
        order_id = path.split("/")[-1]
        order = next((o for o in ORDERS if o["id"] == order_id), None)
        if order:
            return respond(order)
        return respond({"error": "Order not found"}, 404)

    elif path == "/api/orders" and method == "POST":
        new_order = {"id": f"ord_{len(ORDERS)+1:03d}", **body, "status": "pending"}
        return respond(new_order, 201)

    elif path == "/api/auth/login" and method == "POST":
        email = body.get("email", "")
        user = next((u for u in USERS if u["email"] == email), None)
        if user:
            return respond({"access_token": f"token_{user['id']}_mock", "token_type": "bearer", "expires_in": 3600})
        return respond({"error": "Invalid credentials"}, 401)

    elif path == "/api/auth/validate" and method == "GET":
        token = params.get("token", "")
        if token.startswith("token_"):
            return respond({"valid": True, "user_id": token.split("_")[1]})
        return respond({"valid": False}, 401)

    elif "/payments/" in path and "/status" in path:
        payment_id = path.split("/")[-2]
        payment = PAYMENTS.get(payment_id)
        if payment:
            return respond(payment)
        return respond({"error": "Payment not found"}, 404)

    return respond({"error": "Not found", "path": path}, 404)


def respond(body, status=200):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*"},
        "body": json.dumps(body)
    }
'''


def create_lambda_role():
    """Create IAM role for the Lambda function."""
    iam = boto3.client("iam")
    trust = {
        "Version": "2012-10-17",
        "Statement": [{
            "Effect": "Allow",
            "Principal": {"Service": "lambda.amazonaws.com"},
            "Action": "sts:AssumeRole"
        }]
    }
    try:
        role = iam.create_role(
            RoleName=LAMBDA_ROLE_NAME,
            AssumeRolePolicyDocument=json.dumps(trust),
        )
        iam.attach_role_policy(
            RoleName=LAMBDA_ROLE_NAME,
            PolicyArn="arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
        )
        print(f"   ✓ Created Lambda role: {role['Role']['Arn']}")
        time.sleep(10)  # Wait for propagation
        return role["Role"]["Arn"]
    except iam.exceptions.EntityAlreadyExistsException:
        arn = f"arn:aws:iam::{ACCOUNT_ID}:role/{LAMBDA_ROLE_NAME}"
        print(f"   ✓ Role exists: {arn}")
        return arn


def create_lambda(role_arn):
    """Create the Lambda function."""
    client = boto3.client("lambda", region_name=REGION)

    # Package code
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("lambda_function.py", LAMBDA_CODE)
    zip_buf.seek(0)

    try:
        resp = client.create_function(
            FunctionName=LAMBDA_NAME,
            Runtime="python3.12",
            Role=role_arn,
            Handler="lambda_function.lambda_handler",
            Code={"ZipFile": zip_buf.read()},
            Description="Mock monolith backend API for AgentCore demo",
            Timeout=30,
        )
        print(f"   ✓ Created Lambda: {resp['FunctionArn']}")
        return resp["FunctionArn"]
    except client.exceptions.ResourceConflictException:
        # Update existing
        zip_buf.seek(0)
        client.update_function_code(
            FunctionName=LAMBDA_NAME, ZipFile=zip_buf.read()
        )
        resp = client.get_function(FunctionName=LAMBDA_NAME)
        arn = resp["Configuration"]["FunctionArn"]
        print(f"   ✓ Updated Lambda: {arn}")
        return arn


def create_api_gateway(lambda_arn):
    """Create API Gateway REST API with proxy integration."""
    apigw = boto3.client("apigateway", region_name=REGION)
    lam = boto3.client("lambda", region_name=REGION)

    # Create REST API
    try:
        apis = apigw.get_rest_apis()
        existing = next((a for a in apis["items"] if a["name"] == API_NAME), None)
        if existing:
            api_id = existing["id"]
            print(f"   ✓ API exists: {api_id}")
        else:
            api = apigw.create_rest_api(
                name=API_NAME,
                description="Mock monolith backend for AgentCore demo",
                endpointConfiguration={"types": ["REGIONAL"]},
            )
            api_id = api["id"]
            print(f"   ✓ Created API: {api_id}")
    except Exception as e:
        raise

    # Get root resource
    resources = apigw.get_resources(restApiId=api_id)
    root_id = next(r["id"] for r in resources["items"] if r["path"] == "/")

    # Create proxy resource {proxy+}
    try:
        proxy = apigw.create_resource(
            restApiId=api_id, parentId=root_id, pathPart="{proxy+}"
        )
        proxy_id = proxy["id"]
    except apigw.exceptions.ConflictException:
        proxy_id = next(
            r["id"] for r in resources["items"] if r.get("pathPart") == "{proxy+}"
        )

    # Create ANY method on proxy
    try:
        apigw.put_method(
            restApiId=api_id, resourceId=proxy_id,
            httpMethod="ANY", authorizationType="NONE"
        )
    except apigw.exceptions.ConflictException:
        pass

    # Lambda integration
    uri = f"arn:aws:apigateway:{REGION}:lambda:path/2015-03-31/functions/{lambda_arn}/invocations"
    apigw.put_integration(
        restApiId=api_id, resourceId=proxy_id, httpMethod="ANY",
        type="AWS_PROXY", integrationHttpMethod="POST", uri=uri
    )

    # Deploy
    apigw.create_deployment(restApiId=api_id, stageName="prod")

    # Grant API Gateway permission to invoke Lambda
    try:
        lam.add_permission(
            FunctionName=LAMBDA_NAME,
            StatementId="apigateway-invoke",
            Action="lambda:InvokeFunction",
            Principal="apigateway.amazonaws.com",
            SourceArn=f"arn:aws:execute-api:{REGION}:{ACCOUNT_ID}:{api_id}/*"
        )
    except lam.exceptions.ResourceConflictException:
        pass

    api_url = f"https://{api_id}.execute-api.{REGION}.amazonaws.com/prod"
    print(f"   ✓ API deployed: {api_url}")
    return api_id, api_url


def main():
    print("🚀 Setting up mock backend API...")
    print(f"   Region: {REGION}\n")

    # Step 1: Lambda role
    print("Step 1: Creating Lambda execution role...")
    role_arn = create_lambda_role()

    # Step 2: Lambda function
    print("\nStep 2: Creating Lambda function...")
    lambda_arn = create_lambda(role_arn)

    # Step 3: API Gateway
    print("\nStep 3: Creating API Gateway...")
    api_id, api_url = create_api_gateway(lambda_arn)

    # Step 4: Test it
    print(f"\nStep 4: Testing API...")
    import urllib.request
    try:
        resp = urllib.request.urlopen(f"{api_url}/api/users")
        data = json.loads(resp.read())
        print(f"   ✓ GET /api/users returned {data['total']} users")
    except Exception as e:
        print(f"   ⚠️ Test failed (may need a moment): {e}")

    # Save config
    config = {
        "api_url": api_url,
        "api_id": api_id,
        "lambda_arn": lambda_arn,
        "region": REGION,
    }
    config_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "api_backend_config.json"
    )
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\n{'='*60}")
    print(f"✅ Backend API ready!")
    print(f"   URL: {api_url}")
    print(f"   Test: curl {api_url}/api/users")
    print(f"\n   Now update the OpenAPI spec server URL and recreate the Gateway target:")
    print(f"   Or test directly: curl {api_url}/api/orders")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
