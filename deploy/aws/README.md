# AWS deployment files

This directory contains the EC2 Docker Compose stack for the AWS deployment stage.
The API is reachable through Nginx on port 80; port 8000 is not published to the
internet. PostgreSQL is a separate Amazon RDS instance and must stay private.

## Planned layout

- One EC2 `t4g.small` in a public subnet runs Docker, the API, and Nginx.
- RDS PostgreSQL `db.t4g.micro` uses a private DB subnet group spanning two AZs,
  with public access off.
- The RDS security group accepts TCP 5432 only from the EC2 security group.
- An EC2 IAM role supplies Systems Manager access and CloudWatch Logs permissions.
- Public traffic reaches Nginx on port 80 initially; use Systems Manager instead of
  opening SSH to the internet. Add port 443 after configuring HTTPS.
- The app's `DATABASE_URL` is stored in an ignored `.env` file on EC2. Do not commit
  that file or paste its contents into chat.
- An internet gateway provides EC2 connectivity. This low-cost learning layout
  does not use a NAT Gateway.

## Files

- `compose.yml` builds the API from the repository root and runs Alembic migrations
  before starting Uvicorn.
- `nginx.conf` proxies public HTTP traffic to the API container.
- `env.example` is a template only. Replace its placeholders on EC2 and save the
  result as `.env` in this directory.

After the AWS resources are approved and created, the deployment commands will be:

```sh
cd /opt/fastapi-employee-api/deploy/aws
sudo cp env.example .env
sudo chmod 600 .env
# Edit .env with the RDS endpoint and a generated URL-safe database password.
sudo docker compose --env-file .env -f compose.yml up --build -d
```

For automatic deployments, follow [the GitHub Actions CI/CD setup](ci-cd.md).

The EC2 role needs permission for the `awslogs` Docker logging driver to create
log groups and streams and write events. Configure seven-day retention for both
log groups after their first creation. A custom domain and HTTPS certificate can
be added after the initial smoke test. Use fake employee records during the
HTTP-only smoke test; configure HTTPS before sending real employee data. A budget
alert is a notification, not a spending cap.
