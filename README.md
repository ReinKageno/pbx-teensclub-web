# PBx Teens Club Web App

An experimental FastAPI application for the Piwulang Becik Teens Club community. The app uses PostgreSQL for data storage and Alembic to manage database migrations.

## Requirements

- Git (optional)
- Python 3
- PostgreSQL

Install PostgreSQL for your operating system before continuing. Keep the database password you choose; you will need it in the `.env` file.

## Getting started

### 1. Clone the repository

#### Using Git

```bash
git clone https://github.com/ReinKageno/pbx-teensclub-web.git
cd pbx-teensclub-web
```

#### Without Git

Download source code as zip file (can found below `<> Code` button)

Extract and save it somewhere.

### 2. Create and activate a virtual environment

#### Windows (PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate the environment again.

#### Ubuntu

Install Python's virtual environment support if it is not already installed:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip git
```

Create and activate the environment from the project directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Python dependencies

Run this command in the activated environment on either operating system:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Configure PostgreSQL

Create a PostgreSQL database named `pbxteensclub_db`. You can use the PostgreSQL command line (`psql`) on either operating system.

#### Windows (PowerShell)

Open **SQL Shell (psql)** from the Start menu, connect to your local server with the PostgreSQL user you installed, and run:

```sql
CREATE DATABASE pbxteensclub_db;
```

You can also run that statement from PowerShell if `psql` is on your `PATH`:

```powershell
psql -U postgres -c "CREATE DATABASE pbxteensclub_db;"
```

#### Ubuntu

Install and start PostgreSQL:

```bash
sudo apt install postgresql
sudo systemctl enable --now postgresql
```

Create the database using the local PostgreSQL administrator account:

```bash
sudo -u postgres psql
```

At the PostgreSQL prompt, create a login role for the app and make it the database owner. Replace `<password>` with a password you choose, then exit with `\q`:

```sql
CREATE USER pbxteensclub_user WITH PASSWORD '<password>';
CREATE DATABASE pbxteensclub_db OWNER pbxteensclub_user;
\q
```

### Set environment variables

Copy `.env.example` to `.env` and replace the placeholder values with your PostgreSQL username, password, host, and port. The default local PostgreSQL port is `5432`.

Windows (PowerShell):

```powershell
Copy-Item .env.example .env
```

Ubuntu:

```bash
cp .env.example .env
```

Edit `.env` so it contains values like these:

```env
DATABASE_URL="postgresql+psycopg://postgres:your_password@localhost:5432/pbxteensclub_db"
GEN_USER_ID=100000000
```

On Ubuntu, use `pbxteensclub_user` and the password you set above instead of `postgres`. On Windows, use the PostgreSQL username and password you configured. If your password contains reserved URL characters, URL-encode them in `DATABASE_URL`.

### Configure Midtrans donations

Add your Midtrans **Server Key** and **Client Key** to `.env` as `MIDTRANS_SERVER_KEY` and `MIDTRANS_CLIENT_KEY`. Set `MIDTRANS_IS_PRODUCTION=false` while using sandbox keys, and change it to `true` only when using production keys. The donation form uses Snap Checkout in a popup.

In Midtrans Merchant Administration, configure the payment notification URL as
`https://<your-public-domain>/donation/midtrans/notification`. Midtrans calls this endpoint to confirm or cancel donations; it must be
reachable from Midtrans over HTTPS. The server validates each notification signature before changing donation status. The listener checks
the current transaction status with Midtrans to handle delayed or repeated notifications. Failed updates return an error so Midtrans can
retry. Full refunds and chargebacks mark the donation cancelled. The current donation model does not track partial refunds separately.

### Apply database migrations

With the virtual environment active and `.env` configured, run:

```bash
alembic upgrade head
```

The migrations create the RBAC tables, seed the permission catalog and built-in
roles, preserve existing administrators, and assign the standard `user` role to
existing accounts. Newly registered accounts receive that role automatically.

## Run the application

Run the command from the repository root with the virtual environment active. `main.py` starts Uvicorn with auto-reload enabled and listens on port `8000` by default.

Windows (PowerShell):

```powershell
python main.py
```

Ubuntu:

```bash
python3 main.py
```

To use a different port, set `SERVER_PORT` before starting the app.

Windows (PowerShell):

```powershell
$env:SERVER_PORT = "8080"
python main.py
```

Ubuntu:

```bash
SERVER_PORT=8080 python3 main.py
```

When the app starts, it attempts to look up and print the machine's public IP address using [ipify](https://www.ipify.org/). If that lookup fails, the app still starts. By default, open [http://127.0.0.1:8000](http://127.0.0.1:8000) locally, or substitute your chosen port. The interactive API documentation is at `/docs` (for example, [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)). The server listens on all network interfaces, so other devices may be able to connect if your network and firewall allow it.

## Using the app

This is an experimental project and currently has a limited interface. Some actions must be completed through `/docs` or directly in PostgreSQL.

### Create a user

In `/docs`, send a `POST` request to `/user/register` with the required registration data.

### Grant a user administrative access

The `moderator`, `admin`, and `super_admin` roles receive `administration.access`. To grant the `admin` role, connect to `pbxteensclub_db`, check the target username, then run:

```sql
SELECT user_id, username FROM identity.users WHERE username = 'username';

INSERT INTO authorization.user_roles (user_id, role_id)
SELECT u.user_id, r.id
FROM identity.users AS u
CROSS JOIN authorization.roles AS r
WHERE u.username = 'username' AND r.name = 'admin'
ON CONFLICT DO NOTHING;
```

Check the selected username before running the `INSERT` statement. Database changes may be difficult to reverse.
