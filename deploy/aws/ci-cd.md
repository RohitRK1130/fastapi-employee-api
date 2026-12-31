# CI/CD setup

The workflow in `.github/workflows/ci-cd.yml` builds the API Docker image for
pull requests to `main` and pushes to `development` or `main`. A push or manual
run on `main` also deploys that exact commit to EC2 through AWS Systems Manager.

Standard GitHub-hosted Linux runners are free for public repositories. Private
repositories use the monthly Actions minutes included in the GitHub plan and
may incur charges beyond that allowance. AWS Systems Manager Run Command has no
additional charge for EC2 nodes. The workflow only uses short-lived AWS
credentials through GitHub OIDC; do not add AWS access keys, the RDS password,
or the database URL to GitHub.

## EC2 prerequisites

- Install Docker Engine, the Docker Compose plugin, and Git.
- Clone the repository on EC2 and configure `deploy/aws/.env` there. The
  workflow fetches it over HTTPS, so it must be public unless you configure a
  separate secure GitHub authentication method on EC2.
- Record the absolute path to the repository clone. For example, it might be
  `/home/ec2-user/fastapi-employee-api` on Amazon Linux or
  `/home/ubuntu/fastapi-employee-api` on Ubuntu.
- The instance must appear as an online managed node in Systems Manager. Its
  instance role needs `AmazonSSMManagedInstanceCore` and the CloudWatch Logs
  permissions required by `deploy/aws/compose.yml`.
- The GitHub runner and EC2 instance need network access to the public GitHub
  repository. EC2 does not need an inbound SSH rule for this deployment method.

## GitHub repository variables

After setting up the GitHub OIDC identity provider and the restricted deploy
role in IAM, add these repository variables under **Settings → Secrets and
variables → Actions → Variables**:

| Variable | Value |
| --- | --- |
| `AWS_REGION` | `ap-south-1` |
| `AWS_DEPLOY_ROLE_ARN` | ARN of the IAM role assumed by the workflow |
| `EC2_INSTANCE_ID` | Instance ID beginning with `i-` |
| `APP_DIRECTORY` | Absolute path to the clone on EC2 |

These values identify resources; they are not AWS credentials. The IAM role
trust policy must restrict GitHub OIDC to this repository's `main` branch. Its
permissions should allow `ssm:SendCommand` only for `AWS-RunShellScript` on the
chosen EC2 instance, plus `ssm:GetCommandInvocation` to read the command result.

## Deployment behavior

- Pull requests and pushes to `development` only build the image.
- A push to `main` builds first, then deploys if all four repository variables
  are configured. If they are missing, deployment is skipped while the build
  still runs.
- The EC2 deployment fetches the public `main` branch, checks out the workflow's
  commit, and runs Compose. The ignored `.env` file stays on the EC2 host.
- To roll back, revert the deployment commit on `main`; the reverted commit will
  pass through the same build and deployment process.

Do not push this workflow to `main` until EC2 is online in Systems Manager and
the IAM role and repository variables are configured. Otherwise, the build can
run but deployment will be skipped or fail to assume the role.
