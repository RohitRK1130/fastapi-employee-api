# FastAPI Employee Management API

The API uses FastAPI, SQLAlchemy, and PostgreSQL. Alembic migrations manage
database schema changes. Local settings are read from environment variables
and, for development, from `.env`.

## Configure locally

Copy `.env.example` to `.env`, set a local database password in `DATABASE_URL`,
and install the pinned dependencies. Once PostgreSQL is running and the local
database exists, generate and apply the first Alembic migration:

```zsh
cp .env.example .env
python -m pip install -r requirements.txt
alembic revision --autogenerate -m "create employees table"
alembic upgrade head
```

Run the API from the project directory:

```zsh
python -m uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/docs> for Swagger UI. The health endpoint checks
both the API process and its database connection at <http://127.0.0.1:8000/health>.

## Employee endpoints

- `POST /employees` creates an employee and returns `201`.
- `GET /employees?page=1&page_size=20` returns a page of employees.
- `GET /employees/{id}` reads an employee by ID.
- `PUT /employees/{id}` replaces an employee's editable fields.
- `DELETE /employees/{id}` deletes an employee and returns `204`.

Invalid input returns `422`, duplicate email returns `409`, and an unknown
employee ID returns `404`.

## Build and run the API container

The standalone Stage 3 container demonstrates FastAPI without a database
connection. Use `/health/live` to confirm the process is responding; Stage 4
adds PostgreSQL through Docker Compose.

```zsh
docker build -t fastapi-employee-api:stage3 .
docker run -d --name employee-api -p 8000:8000 fastapi-employee-api:stage3
```

Open <http://127.0.0.1:8000/docs> or
<http://127.0.0.1:8000/health/live>. The `.dockerignore` file keeps local
secrets, the virtual environment, and generated files out of the build context.

## Run the API and PostgreSQL with Docker Compose

Set `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` in `.env`. Compose
uses the service name `db` as the API's database hostname and stores PostgreSQL
data in the `postgres_data` named volume.

```zsh
docker compose up --build
```

The API service applies Alembic migrations after the database health check
passes, then starts Uvicorn. PostgreSQL is reachable from the API on the
Compose network and is not published on a host port. Use `docker compose logs
-f api` or `docker compose logs -f db` to follow individual services. Running
`docker compose down` removes containers but keeps the named volume; adding
`-v` removes the database volume and its data.

## Deploy to EC2 with GitHub Actions

The default EC2 deployment uses the project-root `docker-compose.yml`. It runs
FastAPI and PostgreSQL on the same EC2 host, stores PostgreSQL data in the
`postgres_data` Docker volume, and serves the API on port 8000. This SSH pipeline
does not use the separate RDS/Nginx stack under `deploy/aws/`.

On a push to `main`, `.github/workflows/deploy.yml` installs the Python
dependencies, runs pytest if test files exist, builds the Docker image in CI,
copies the application files to EC2 over SSH, runs Docker Compose there, and
checks `http://localhost:8000/health`. A pull request to `main` runs the checks
without deploying. Manual deployment is available from the `main` branch. The
development branch workflow only builds the Docker image.

There are currently no pytest files in this repository. The workflow reports
that and skips pytest; it does not invent test coverage.

The Compose deployment builds before replacing containers, but a Compose
restart can briefly interrupt requests. It does not provide zero downtime. The
workflow never runs `docker compose down -v`, removes Docker volumes, or deletes
database data.

### Create the EC2 instance

In the AWS Console, open **EC2** in the same Region where you want to keep the
server (for this project, `ap-south-1`, Mumbai). Choose **Launch instance** and
use these settings:

1. Name it `fastapi-employee-api`.
2. Select **Ubuntu Server 24.04 LTS, 64-bit (Arm)** and instance type `t4g.small`
   if the console marks it Free Tier eligible for your account. `t4g.small` is
   Arm-based; the project Docker image supports Arm64. Eligibility depends on
   account age and plan, so check the current EC2 Free Tier panel before
   launching. AWS currently lists eligible instance types and limits in its
   [EC2 Free Tier guide](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html).
3. Create and download a login key pair, for example
   `fastapi-ec2-login.pem`. Keep it outside the repository.
4. Use the default VPC and a public subnet, and enable **Auto-assign public IP**.
5. Create a security group. Add TCP 22 from **My IP** for your own setup
   connection, and TCP 8000 from **My IP** for your browser smoke test. GitHub's
   hosted runner also needs TCP 22 access to deploy; its addresses change, so
   see the security group guidance below before adding runner access.
6. Set the root EBS volume to `gp3`, 20 GiB. Keep your total EBS use within your
   account's free allowance; AWS currently lists up to 30 GB under its
   [EBS Free Tier pricing](https://aws.amazon.com/ebs/pricing/).
7. Launch the instance, then copy its public IPv4 address. Avoid creating a
   NAT Gateway, RDS database, load balancer, or Elastic IP for this single-host
   learning setup.

From your Mac, lock down the downloaded login key and connect:

```sh
chmod 400 ~/Downloads/fastapi-ec2-login.pem
ssh -i ~/Downloads/fastapi-ec2-login.pem ubuntu@YOUR_EC2_PUBLIC_IP
```

The AWS account Free Plan currently lasts up to six months or until credits are
used, whichever happens first. Review the account's Free Tier and billing pages
before launch and monitor them after deployment. EC2, storage, snapshots,
public IPv4, data transfer, and GitHub Actions can have costs outside the
allowances. See [AWS Free Tier terms](https://aws.amazon.com/free/terms/).

### EC2 prerequisites

Use an Ubuntu EC2 host with Docker Engine, the Docker Compose plugin, `curl`, and
an SSH server. The deployment user should be `ubuntu`, have Docker access, and
be able to write to `/home/ubuntu/fastapi-project`. Git is optional on EC2
because GitHub Actions transfers the source files directly.

Install Docker using Docker's Ubuntu package repository:

```sh
sudo apt-get update
sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
sudo tee /etc/apt/sources.list.d/docker.sources >/dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker ubuntu
sudo systemctl enable --now docker
```

Log out and reconnect so the `ubuntu` user receives the Docker group membership,
then check:

```sh
docker compose version
docker ps
```

Create the deployment directory and its private environment file once on EC2:

```sh
sudo mkdir -p /home/ubuntu/fastapi-project
sudo chown ubuntu:ubuntu /home/ubuntu/fastapi-project
cd /home/ubuntu/fastapi-project
nano .env
```

On your Mac, generate a URL-safe password:

```sh
openssl rand -hex 24
```

Enter these settings in the EC2 `.env`, replacing the password placeholder with
that generated value:

```dotenv
APP_NAME=Employee Management API
LOG_LEVEL=INFO
POSTGRES_DB=employee_db
POSTGRES_USER=employee_app
POSTGRES_PASSWORD=REPLACE_WITH_GENERATED_HEX_PASSWORD
```

Keep this EC2 `.env` file out of GitHub. Compose uses the `POSTGRES_*` values to
configure PostgreSQL and builds the API's database URL from them; the `.env`
file is not transferred by the workflow. Do not use the placeholder password.

### SSH key and host verification

Create a dedicated automation key on your Mac. Keep it outside the repository:

```sh
ssh-keygen -t ed25519 -N "" -C "github-actions-fastapi" -f ~/.ssh/fastapi_ec2_deploy
```

Add the contents of `~/.ssh/fastapi_ec2_deploy.pub` to the `ubuntu` user's
`~/.ssh/authorized_keys` on EC2. For example, in an EC2 session:

```sh
mkdir -p ~/.ssh
chmod 700 ~/.ssh
cat >> ~/.ssh/authorized_keys <<'PUBLIC_KEY'
PASTE_THE_SINGLE_LINE_FROM_fastapi_ec2_deploy.pub_HERE
PUBLIC_KEY
chmod 600 ~/.ssh/authorized_keys
```

Do not copy the private key into the project.

The workflow verifies the EC2 host key against a fingerprint before connecting.
On EC2, get the SSH host key fingerprint through a trusted console or Systems
Manager session:

```sh
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

The command prints a fingerprint beginning with `SHA256:`. Save just that
fingerprint in the GitHub secret `EC2_HOST_KEY_FINGERPRINT`. The workflow
scans the exact `EC2_HOST` and `EC2_PORT` target, compares the returned key to
this trusted fingerprint, and then uses that key with strict host checking.
This avoids a hostname or port mismatch in a manually copied known-hosts line.

Do not use a fingerprint obtained only from `ssh-keyscan`; retrieve it from
EC2 through a trusted console or Systems Manager session.

### Security group and SSH access

The EC2 security group must allow TCP 8000 from your own IP address so you can
open the API. The GitHub-hosted runner also needs to reach SSH on TCP 22.
GitHub-hosted runner addresses are dynamic; GitHub updates its published ranges
weekly and does not recommend using those broad ranges as allowlists. See
[GitHub's runner IP guidance](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

Choose the SSH source range deliberately before enabling this workflow. A
static-IP runner or a self-hosted runner is preferable to allowing SSH from
everywhere. If you choose a broad SSH rule for a learning instance, use the
dedicated `ubuntu` account, key authentication only, and no root SSH login.
The workflow uses strict host-key checking and does not disable SSH host
verification. Do not open PostgreSQL port 5432 to the internet.

GitHub-hosted runner IP ranges are not suitable for a small stable allowlist;
see [GitHub's IP guidance](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).
For this learning deployment, if you cannot use a runner with a fixed public
IP, add a separate inbound SSH rule from `0.0.0.0/0` only after understanding
that it exposes the SSH service to the internet. Keep password login disabled,
use the `ubuntu` account and dedicated key, and remove the rule when the
deployment is no longer needed. Keep port 8000 restricted to your own IP for
the demo.

### GitHub repository secrets

In **GitHub → Settings → Secrets and variables → Actions → Repository secrets**,
add:

| Secret | Value |
| --- | --- |
| `EC2_HOST` | EC2 public IPv4 address or public DNS name |
| `EC2_USER` | `ubuntu` |
| `EC2_SSH_KEY` | Entire private key from `~/.ssh/fastapi_ec2_deploy` |
| `EC2_HOST_KEY_FINGERPRINT` | The `SHA256:...` fingerprint from EC2's `ssh-keygen` output |
| `EC2_PORT` | Optional; defaults to `22` |
| `EC2_DEPLOY_PATH` | Optional; defaults to `/home/ubuntu/fastapi-project` |

Never print or commit the private key. The workflow does not print GitHub
secrets in its logs. If the EC2 public IP changes, update `EC2_HOST` and
confirm the host key fingerprint for the new instance before updating the
GitHub secret.

### Deploy and verify

Push to `development` first to confirm its image-build workflow runs. Open a pull
request to `main`; `.github/workflows/deploy.yml` runs checks on that pull
request but does not deploy. After EC2 and GitHub secrets are configured, merge
the pull request to `main`. A push to `main` starts the SSH deployment. To
deploy manually, run **Actions → Deploy to EC2 → Run workflow** on `main`.

Open these URLs using the EC2 public IPv4 address:

- `http://EC2_PUBLIC_IP:8000/health` — should return `{"status":"ok","database":"ok"}`.
- `http://EC2_PUBLIC_IP:8000/docs` — FastAPI's interactive API documentation.

The root Compose file does not add Nginx or HTTPS; this is an API endpoint, not
a separate frontend website. Use fake employee data over HTTP. Configure HTTPS
before using real employee data.

### Monitor, troubleshoot, and roll back

Open **GitHub → Actions** to see dependency installation, test detection, Docker
build, file transfer, Compose status, and the remote health-check result. On the
EC2 host, inspect the app with:

```sh
cd /home/ubuntu/fastapi-project
docker compose ps
docker compose logs --tail=100 api
docker compose logs --tail=100 db
curl -i http://localhost:8000/health
```

If SSH fails, check `EC2_HOST`, `EC2_USER`, port 22 reachability, the public key
in `authorized_keys`, and that `EC2_HOST_KEY_FINGERPRINT` matches the ED25519
host key shown on EC2. If Compose fails, check that `.env` exists, Docker
Compose works for `ubuntu`, and port 8000 is available. The workflow prints
recent Compose logs when deploy or health verification fails.

To roll back application code, revert the deployment commit on `main`; the
revert push redeploys that revision. This does not reverse database schema
migrations. The `postgres_data` volume remains in place across deployments.
