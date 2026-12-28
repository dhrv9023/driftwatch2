"""Texts that hold a secret, for the redaction tests and the privacy matrix (owner condition C1).

``{s}`` is the part that must never be stored. No secret is written here: tests fill it in at run
time.
"""

KEY = "PRIVATE " + "KEY"

SHAPES = {
    # Names with a prefix: "\b" does not match after an underscore.
    "db-password": "DB_PASSWORD={s}",
    "aws-secret": "AWS_SECRET_ACCESSKEY={s}/x+y",
    "aws-secret-lower": "aws_secret_access_key = {s}",
    "client-secret": "client_secret={s}",
    "client-secret-query": "grant_type=x&client_secret={s}&scope=y",
    "hyphen-name": "db-password: {s}",
    "camel-name": "clientSecret: {s}",
    "mixed-case": "Db_PassWord={s}",
    "no-separator": "PGPASSWORD={s} psql",
    "pwd": "MYSQL_PWD={s}",
    "pass": "SMTP_PASS={s}",
    "passphrase": "passphrase: {s}",
    "numbered": "PASSWORD_2={s}",
    "secret-key-base": "SECRETKEY_BASE={s}",
    "private-key-name": "private_key={s}",
    "access-key-words": "access key: {s}",
    "account-key": "AccountKey={s};EndpointSuffix=x",
    "refresh-token": "refresh_token={s}",
    # Values.
    "double-quotes": 'password="{s}"',
    "single-quotes": "password='{s}'",
    "json": '{{"db_password": "{s}"}}',
    "json-in-text": '{{\\"db_password\\": \\"{s}\\"}}',
    "short-quoted-start": 'password="a {s}"',
    "spaces": 'password="my {s} word"',
    "escaped-quote": 'password="a\\"{s}" next',
    "line-break-in-quotes": 'password="one\n{s}"',
    "crlf-in-quotes": 'password="one\r\n{s}"',
    "yaml-block": "password: |\n  {s}",
    "open-quote": 'password="{s}',
    "comma": "password=abcd,{s}",
    "unicode": "password=пароль{s}",
    "right-to-left": "password=סיסמה{s}",
    "arrow": 'password => "{s}"',
    "walrus": "password := {s}",
    "spaced": "password = {s}",
    # Addresses with a password.
    "redis": "redis://:{s}@cache:6379/0",
    "redis-user": "rediss://default:{s}@cache:6379/0",
    "postgres": "postgresql+psycopg://app:{s}@db/app",
    "password-with-at": "postgres://app:a@{s}@db/app",
    "password-with-colon": "amqp://app:a:{s}@mq",
    "token-as-user": "https://{s}{s}@git.example.org/x",
    # Key blocks.
    "pem-legacy": (
        f"-----BEGIN RSA {KEY}-----\nProc-Type: 4,ENCRYPTED\nDEK-Info: AES-128-CBC,0A\n\n"
        f"{{s}}\n-----END RSA {KEY}-----"
    ),
    "pem-crlf": f"-----BEGIN {KEY}-----\r\n{{s}}\r\n-----END {KEY}-----",
    "pem-one-line": f"-----BEGIN {KEY}-----\\n{{s}}\\n-----END {KEY}-----",
    "pem-cut-off-after-header": f"-----BEGIN RSA {KEY}-----\nProc-Type: 4,ENCRYPTED\n\n{{s}}",
    "openssh": f"-----BEGIN OPENSSH {KEY}-----\n{{s}}\n-----END OPENSSH {KEY}-----",
    "pgp": (
        f"-----BEGIN PGP {KEY} BLOCK-----\nVersion: Tool v2-1\nComment: a-b\n\n{{s}}\n=aB1c\n"
        f"-----END PGP {KEY} BLOCK-----"
    ),
    # Known key forms after an underscore.
    "sk-after-underscore": "my_sk-{s}{s}",
    "ghp-after-underscore": "x_ghp_{s}{s}",
    "bearer-after-underscore": "x_bearer {s}",
    # Phase 4 closing audit, F5.
    "cookie": "Cookie: sessionid={s}; theme=dark",
    "cookie-second": "cookie: theme=dark; sid={s}",
    "cookie-quoted": 'Cookie: a=b; sid="{s}"; c=d',
    "cookie-json": '{{"Cookie": "sid={s}"}}',
    "cookie-after-token": "Cookie: csrf_token={s}; sid={s}",
    "set-cookie": "Set-Cookie: sid={s}; HttpOnly; Path=/",
    "authorization-token": "Authorization: Token {s}",
    "authorization-apikey": "authorization: ApiKey {s}",
    "authorization-bare": "Authorization: {s}",
    "authorization-digest": 'Authorization: Digest username="u", response="{s}"',
    "proxy-authorization": "Proxy-Authorization: Negotiate {s}",
    "gitlab": "glpat-{s}{s}",
    "npm": "npm_{s}{s}",
    "hugging-face": "hf_{s}{s}",
    "google-api": "AIza{s}{s}",
    "google-oauth": "ya29.{s}{s}",
    "pypi": "pypi-{s}{s}",
    "sendgrid": "SG.{s}.{s}{s}",
    "slack-webhook": "https://hooks.slack.com/services/T00/B00/{s}",
    "master-key": "MASTER_KEY={s}",
    "auth-key": "auth_key: {s}",
    "passcode": "passcode={s}",
    "secret-blob": "SECRET_BLOB={s}",
    "secret-b64": "secret_b64: {s}",
    "full-width-equals": "password\uff1d{s}",
    "full-width-colon": "password\uff1a {s}",
    "no-break-space": "password\u00a0=\u00a0{s}",
}
