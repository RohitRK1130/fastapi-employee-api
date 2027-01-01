# CI/CD deployment to EC2

The GitHub Actions workflow at `.github/workflows/ci-cd.yml` builds the Docker
image for pull requests to `main` and pushes to `development` or `main`. A push
to `main` builds the image, then deploys that exact commit to EC2 through AWS
Systems Manager (SSM) Run Command. This is a direct deployment to the EC2 host;
it does not require an inbound SSH rule or a long-lived AWS key in GitHub.

The deploy job checks its configuration and waits for the Compose services to
be healthy. If a deployment fails, its GitHub Actions log includes the Compose
status and recent container logs.

## 1. Prepare EC2

The EC2 instance needs:

- Docker Engine, Git, and a recent Docker Compose plugin that supports
  `docker compose up --wait`.
- An instance profile with `AmazonSSMManagedInstanceCore`. The EC2 instance must
  show as an online managed node in Systems Manager.
- The CloudWatch Logs permissions used by the `awslogs` logging driver in
  `deploy/aws/compose.yml`.
- Outbound internet access to GitHub and Docker Hub. It also needs network access
  to the private RDS endpoint on port 5432.

Clone this repository under `/opt` as root so the SSM deployment command and the
Git checkout use the same owner. For example:

```sh
sudo git clone https://github.com/RohitRK1130/fastapi-employee-api.git /opt/fastapi-employee-api
sudo cp /opt/fastapi-employee-api/deploy/aws/env.example /opt/fastapi-employee-api/deploy/aws/.env
sudo chmod 600 /opt/fastapi-employee-api/deploy/aws/.env
sudoedit /opt/fastapi-employee-api/deploy/aws/.env
```

Set `APP_DIRECTORY` to `/opt/fastapi-employee-api`. Put the real RDS endpoint
and generated password in the EC2 `.env` file. Keep it only on EC2; it is
ignored by Git and must not be added to the repository. SSM Run Command runs the
deployment shell as root on Linux, so the GitHub role must be trusted only for
this repository's production branch and this EC2 target.

The EC2 clone must be fetchable by HTTPS without authentication for this
workflow as written. This is true for a public GitHub repository. A private
repository needs a separate authenticated source delivery method before this
workflow can fetch updates on EC2.

## 2. Configure GitHub OIDC in AWS

In AWS IAM, add a **Web identity** identity provider with provider URL
`https://token.actions.githubusercontent.com` and audience `sts.amazonaws.com`.
Create an IAM role for GitHub Actions that trusts only this repository's `main`
branch. For the current repository, the trust policy subject is:

```text
repo:RohitRK1130/fastapi-employee-api:ref:refs/heads/main
```

The trust policy should check both the `aud` and `sub` claims. Attach a
permissions policy to this role that grants:

- `ssm:SendCommand` for the single EC2 instance and the AWS-managed
  `AWS-RunShellScript` document in `ap-south-1`.
- `ssm:GetCommandInvocation` on `*` (this SSM action does not support
  resource-level permissions).

For this repository, the role trust relationship has this shape. Replace the
AWS account ID; keep the repository and branch subject exact:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<AWS_ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:RohitRK1130/fastapi-employee-api:ref:refs/heads/main"
        }
      }
    }
  ]
}
```

Attach a permissions policy like this to the role. Replace the AWS account ID
and EC2 instance ID:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "ssm:SendCommand",
      "Resource": [
        "arn:aws:ssm:ap-south-1::document/AWS-RunShellScript",
        "arn:aws:ec2:ap-south-1:<AWS_ACCOUNT_ID>:instance/<EC2_INSTANCE_ID>"
      ]
    },
    {
      "Effect": "Allow",
      "Action": "ssm:GetCommandInvocation",
      "Resource": "*"
    }
  ]
}
```

Do not grant the GitHub role broad EC2 or administrator access. Sending an SSM
shell command allows that role to run deployment commands on the selected EC2
instance.

GitHub's AWS OIDC setup guide has the current trust-policy steps and notes for
repositories using immutable subject claims:
[Configure OpenID Connect in AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws).
See AWS's [SSM IAM policy examples](https://docs.aws.amazon.com/systems-manager/latest/userguide/security_iam_id-based-policy-examples.html)
for restricting `SendCommand` to a document and specific instances.

## 3. Add GitHub repository variables

In the repository, open **Settings → Secrets and variables → Actions → Variables**
and create these repository variables. They identify the deployment resources;
they are not credentials.

| Variable | Example value |
| --- | --- |
| `AWS_REGION` | `ap-south-1` |
| `AWS_DEPLOY_ROLE_ARN` | `arn:aws:iam::<account-id>:role/<github-deploy-role>` |
| `EC2_INSTANCE_ID` | `i-0123456789abcdef0` |
| `APP_DIRECTORY` | `/opt/fastapi-employee-api` |

The workflow gets short-lived AWS credentials using GitHub OIDC. Do not add
AWS access keys, the RDS password, or `DATABASE_URL` to GitHub.

## 4. Deploy and confirm it is live

Pull requests to `main` and pushes to `development` only build the image. After
the AWS and GitHub setup above is complete, merge the approved code into `main`
or push a commit to `main`. The Actions run should show both **Build API image**
and **Deploy to EC2 through Systems Manager** succeeding. A manual run deploys
only when selected on the `main` branch.

Open the EC2 public DNS name or public IP in a browser:

```text
http://<ec2-public-dns-or-ip>/health
```

It should return `{"status":"ok","database":"ok"}`. The API docs are at
`/docs`. The EC2 security group must allow inbound TCP port 80 for this initial
HTTP deployment; configure HTTPS before using real employee data.

If the build succeeds but the deploy job fails, check the job log for a missing
repository variable, an OIDC role trust or permissions error, an offline SSM
managed node, or a Docker Compose health failure. The SSM command output and
recent Compose logs appear in the failed job.

To roll back, revert the deployment commit on `main`; that commit will pass
through the same deployment workflow.

## Cost notes

This workflow creates no AWS resources. GitHub-hosted runner use may count
toward your GitHub Actions minutes, depending on repository visibility and plan.
SSM Run Command has no additional charge for EC2 nodes. The EC2, RDS, CloudWatch
Logs ingestion/storage, and data transfer continue to incur their normal AWS
charges.
