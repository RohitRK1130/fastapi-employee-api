# CI/CD deployment choice

The active deployment workflow is documented in the project [README](../../README.md#deploy-to-ec2-with-github-actions). It uses GitHub Actions over SSH and the root `docker-compose.yml` to run FastAPI and PostgreSQL on one EC2 instance.

The `compose.yml` in this directory is a separate RDS and Nginx deployment example. It is not used by the active SSH workflow. Do not configure both deployment approaches on the same instance unless you intentionally adapt the ports, environment, database, and workflow.
