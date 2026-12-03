#!/usr/bin/env python3
"""Provision least-privilege MySQL users with SSL and store each user's password in AWS Secrets Manager."""

import argparse
import json
import secrets
import ssl
import string
from pathlib import Path

import boto3
import pymysql


def generate_password(length: int = 24) -> str:
    """Generate a MySQL- and shell-safe random password."""
    alphabet = string.ascii_letters + string.digits + "!@#%^&*_-+="
    return "".join(secrets.choice(alphabet) for _ in range(length))


def build_user_sql(username: str, password: str, db_name: str, role: str, require_x509: bool = False) -> list[str]:
    """Return parameterized-safe DDL statements for creating a least-privilege MySQL user."""
    if not username.replace("_", "").isalnum():
        raise ValueError(f"Invalid MySQL username: {username}")
    if not db_name.replace("_", "").isalnum():
        raise ValueError(f"Invalid MySQL database name: {db_name}")

    tls_clause = "REQUIRE X509" if require_x509 else "REQUIRE SSL"
    escaped_pw = password.replace("'", "''")

    if role == "readonly":
        privs = f"GRANT SELECT ON `{db_name}`.* TO '{username}'@'%'"
    elif role == "loader":
        privs = (
            f"GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, INDEX, ALTER, CREATE VIEW "
            f"ON `{db_name}`.* TO '{username}'@'%'"
        )
    else:
        raise ValueError(f"Unsupported role: {role}")

    return [
        f"CREATE USER IF NOT EXISTS '{username}'@'%' IDENTIFIED BY '{escaped_pw}' {tls_clause}",
        f"ALTER USER '{username}'@'%' IDENTIFIED BY '{escaped_pw}' {tls_clause}",
        privs,
        "FLUSH PRIVILEGES",
    ]


def upsert_secret(sm_client, secret_name: str, payload: dict, description: str) -> str:
    """Create or update a JSON secret in AWS Secrets Manager and return its ARN."""
    secret_str = json.dumps(payload)
    try:
        resp = sm_client.create_secret(
            Name=secret_name,
            Description=description,
            SecretString=secret_str,
        )
        return resp["ARN"]
    except sm_client.exceptions.ResourceExistsException:
        resp = sm_client.put_secret_value(
            SecretId=secret_name,
            SecretString=secret_str,
        )
        return resp["ARN"]


def get_secret_json(sm_client, secret_id: str) -> dict:
    resp = sm_client.get_secret_value(SecretId=secret_id)
    return json.loads(resp["SecretString"])


def open_tls_connection(
    host: str,
    port: int,
    user: str,
    password: str,
    database: str,
    ca_path: str,
    client_cert: str | None = None,
    client_key: str | None = None,
    verify_hostname: bool = True,
):
    ctx = ssl.create_default_context(cafile=ca_path)
    ctx.check_hostname = verify_hostname
    ctx.verify_mode = ssl.CERT_REQUIRED
    if client_cert and client_key:
        ctx.load_cert_chain(certfile=client_cert, keyfile=client_key)
    return pymysql.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        database=database,
        ssl=ctx,
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=15,
    )


def provision_users(args):
    cfn = boto3.client("cloudformation", region_name=args.region)
    sm = boto3.client("secretsmanager", region_name=args.region)
    outputs = {
        o["OutputKey"]: o["OutputValue"]
        for o in cfn.describe_stacks(StackName=args.stack_name)["Stacks"][0]["Outputs"]
    }
    admin = get_secret_json(sm, outputs["AdminSecretArn"])
    db_name = outputs.get("DBName", args.database)
    host = args.host or outputs["DBEndpoint"]
    port = args.port

    users_spec = [
        ("nsrl_app_user", "readonly", f"{args.stack_name}/nsrl-app-user", "Read-only NSRL Web App query user"),
        ("nsrl_loader_user", "loader", f"{args.stack_name}/nsrl-loader-user", "ETL/CI-CD NSRL data loader user"),
    ]

    conn = open_tls_connection(
        host=host,
        port=port,
        user=admin["username"],
        password=admin["password"],
        database=db_name,
        ca_path=args.ca_bundle,
        verify_hostname=(host == outputs["DBEndpoint"]),
    )
    created = []
    try:
        with conn.cursor() as cur:
            for uname, role, secret_name, desc in users_spec:
                pw = generate_password()
                for stmt in build_user_sql(uname, pw, db_name, role, require_x509=args.require_x509):
                    cur.execute(stmt)
                secret_arn = upsert_secret(
                    sm,
                    secret_name,
                    {
                        "engine": "mysql",
                        "host": outputs["DBEndpoint"],
                        "port": 3306,
                        "dbname": db_name,
                        "username": uname,
                        "password": pw,
                        "role": role,
                        "require_ssl": True,
                        "require_x509": args.require_x509,
                    },
                    desc,
                )
                created.append({"username": uname, "role": role, "secret_name": secret_name, "secret_arn": secret_arn})
        conn.commit()
    finally:
        conn.close()

    print(json.dumps({"status": "OK", "database": db_name, "users": created}, indent=2))


def test_secret_connect(args):
    sm = boto3.client("secretsmanager", region_name=args.region)
    sec = get_secret_json(sm, args.secret_id)
    host = args.host or sec["host"]
    port = args.port or int(sec.get("port", 3306))
    conn = open_tls_connection(
        host=host,
        port=port,
        user=sec["username"],
        password=sec["password"],
        database=sec.get("dbname", args.database),
        ca_path=args.ca_bundle,
        client_cert=args.client_cert,
        client_key=args.client_key,
        verify_hostname=(host == sec.get("host")),
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT CURRENT_USER() AS current_user_id, DATABASE() AS active_db, VERSION() AS version")
            info = cur.fetchone()
            cur.execute("SHOW STATUS WHERE Variable_name IN ('Ssl_version', 'Ssl_cipher')")
            tls_rows = {r["Variable_name"]: r["Value"] for r in cur.fetchall()}
            cur.execute("SELECT COUNT(*) AS file_count FROM nsrl_file")
            cnt = cur.fetchone()["file_count"]
    finally:
        conn.close()
    print(json.dumps({"status": "CONNECTED", "user_info": info, "tls": tls_rows, "nsrl_file_count": cnt}, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Manage MySQL users in AWS Secrets Manager with TLS/SSL.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_prov = sub.add_parser("provision", help="Create nsrl_app_user & nsrl_loader_user and store secrets in Secrets Manager.")
    p_prov.add_argument("--stack-name", required=True)
    p_prov.add_argument("--region", default="us-east-1")
    p_prov.add_argument("--host", default=None, help="Override host (e.g., 127.0.0.1 when using SSM port forwarding).")
    p_prov.add_argument("--port", type=int, default=3306)
    p_prov.add_argument("--database", default="jj_nsrl")
    p_prov.add_argument("--ca-bundle", default="global-bundle.pem")
    p_prov.add_argument("--require-x509", action="store_true")

    p_test = sub.add_parser("test-connect", help="Connect to MySQL using a Secrets Manager secret + SSL/TLS.")
    p_test.add_argument("--secret-id", required=True)
    p_test.add_argument("--region", default="us-east-1")
    p_test.add_argument("--host", default=None)
    p_test.add_argument("--port", type=int, default=None)
    p_test.add_argument("--database", default="jj_nsrl")
    p_test.add_argument("--ca-bundle", default="global-bundle.pem")
    p_test.add_argument("--client-cert", default=None)
    p_test.add_argument("--client-key", default=None)

    args = parser.parse_args()
    if args.cmd == "provision":
        provision_users(args)
    else:
        test_secret_connect(args)


if __name__ == "__main__":
    main()
