# Maven Fud Bot

An async, PostgreSQL-backed Telegram bot for subscription-gated, authorized file upload intake. It deliberately contains no security-bypass, evasion, or unauthorized software-modification functionality.

## Capabilities

- Telegram registration, profile, subscription, orders, license, usage, and settings menu.
- Manual crypto wallet workflow: a user selects a plan, pays to the configured address, submits a transaction ID, and an admin verifies it before activation.
- Encrypted license key storage (Fernet), one license per account, revocation and date extension controls.
- PostgreSQL audit trail, payment/order history, daily quota (25 by default), Redis rate limits, upload-size checks, safe filenames, private temporary storage and cleanup.
- Async worker queue, structured rotating logs, Docker restart policy, Alembic schema management.

## Quick start

1. Create a Telegram bot with BotFather and copy `.env.example` to `.env`. `POSTGRES_PASSWORD` must be the same password used in `DATABASE_URL` (URL-encode it if it contains reserved URL characters).
2. Generate the encryption key with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`; set `FERNET_KEY`. Set a strong `POSTGRES_PASSWORD`, your wallet address, and numeric `ADMIN_TELEGRAM_IDS`.
3. Start it: `docker compose up -d --build`.
4. Watch startup: `docker compose logs -f bot`. The container runs `alembic upgrade head` before the bot starts.

## User and admin commands

Users use `/start`, choose a plan, then submit `/tx ORDER_ID TRANSACTION_ID`. Upload a Telegram document only while an active subscription and quota remain.

Admins use `/admin`, `/confirm ORDER_ID`, `/fail ORDER_ID`, `/revoke TELEGRAM_ID`, `/extend TELEGRAM_ID DAYS`, and `/broadcast MESSAGE`. Confirmation creates or updates the encrypted license and activates the subscription atomically in the database.

## Production VPS guide (Ubuntu)

Install Docker Engine and the Compose plugin, clone the repository, create `.env` with restrictive permissions (`chmod 600 .env`), then run `docker compose up -d --build`. `restart: unless-stopped` makes services start after reboots. Put the host behind normal firewall rules and do not expose PostgreSQL or Redis ports.

For an OS-level alternative, create `/etc/systemd/system/maven-fud-bot.service` with `ExecStart=/usr/bin/docker compose up`, `ExecStop=/usr/bin/docker compose down`, `WorkingDirectory=/opt/maven-fud-bot`, `Restart=always`, then run `systemctl daemon-reload && systemctl enable --now maven-fud-bot`.

## Backup and operations

Create encrypted off-host PostgreSQL backups daily: `docker compose exec -T postgres pg_dump -U maven maven_fud | gzip > backups/maven_fud-$(date +%F).sql.gz`. Test restores regularly in an isolated database. Persist `postgres_data`, `redis_data`, and logs with managed backups; upload files are intentionally ephemeral. Rotate `logs/bot.log` automatically and monitor both bot container logs and audit records.

## Development

Create a virtual environment, install `pip install -r requirements.txt`, set local environment variables, run `alembic upgrade head`, then `python -m app.main`. Run unit tests with `pytest`.

Before production, verify the configured administrator IDs, use a dedicated wallet, keep the Fernet key in a secret manager, and put retention rules on off-host database backups. The bot uses long polling; if you switch to webhooks, terminate TLS at a reverse proxy and configure Telegram’s webhook before changing the runner.

### Adding a crypto gateway

Keep the `Payment` state machine unchanged: gateway callbacks must validate the provider signature, look up the immutable `order_id`, record the provider transaction ID once, and call `confirm_payment` only after the gateway reports final settlement. Never activate from a client-side callback.
