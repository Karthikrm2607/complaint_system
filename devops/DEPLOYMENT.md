# Jenkins Deployment Contract

## Branch Behavior

Configure the deployment Multibranch Pipeline with script path `devops/jenkins/Jenkinsfile` and a Linux agent labeled `linux-docker-terraform`. Configure the Git provider/webhook or multibranch build strategy to start this deployment job for merged PR updates to `dev`, `qa`, and `main` only; do not start it for ordinary feature pushes. Jenkins branch settings are external to this repository. `main` is the production target.

Protect the three deployment branches and require reviewed PRs. Use merge commits only: the Jenkinsfile checks that a deployment-branch `HEAD` has at least two parents and fails closed otherwise. Direct pushes and squash/rebase merge commits cannot deploy. This Git ancestry test proves that the commit is a merge commit, not independently that a hosting provider approved a PR; branch protection and webhook filtering provide that policy boundary. Feature-branch PR validation can use a separate validation-only job, or a configured PR build strategy that does not deploy.

Protect `dev`, `qa`, and `main` in the Git host so the intended feature-to-dev, dev-to-qa, and qa-to-main review/merge policy is enforced. Jenkins sees branch updates; it cannot enforce the source-branch promotion policy by itself. Configure webhooks in Jenkins/Git-host settings; a repository file cannot create those external webhook registrations.

Configure the Git checkout credential in Jenkins' Multibranch SCM settings. Restrict who can start `telecom-etl-trigger`, especially requests targeting `main`; the selected Jenkins credential determines the AWS/Airflow authority.

## Jenkins Credentials

Create these credentials for each environment (`dev`, `qa`, `main`):

| Credential ID | Jenkins type | Contents/use |
| --- | --- | --- |
| `telecom-aws-<env>` | AWS Credentials | Access key, secret key, and optional session token used by Terraform and AWS CLI in that deployment build |
| `telecom-aws-trigger-<env>` | AWS Credentials | Restricted stage-run identity for starting/inspecting Glue jobs and checking selected S3 prefixes |
| `telecom-<env>-deployment-config` | Secret file | Non-secret environment settings; use `deployment-config.example.json` as the shape, then replace every placeholder |
| `telecom-airflow-<env>-ssh` | SSH Username with private key | Restricted account/key allowed to sync DAG files into that environment's Airflow DAG folder |
| `telecom-airflow-<env>-api` | Username/password | Restricted Airflow API user used by the agent-trigger pipeline |

The role/user behind `telecom-aws-<env>` must have least-privilege S3, Glue, IAM create/update, `iam:PassRole`, and Terraform state permissions for deployment. The role/user behind `telecom-aws-trigger-<env>` should only start/inspect Glue runs and list expected S3 prefixes. Credential IDs are references, not credentials. Do not put access keys, secret keys, tokens, passwords, or private keys in Git, Terraform variables, Docker build args, or Airflow JSON.

The deployment config file contains the selected `ENVIRONMENT`, region, data/artifact/state bucket names, Secrets Manager secret name, VPC/subnet/security-group IDs, Airflow host/DAG path/API URL, Airflow AWS connection ID, and the workflow table/prefix definitions. It must match the example shape. Use a distinct Airflow host and DAG folder for each environment, or a single environment's config will overwrite another's DAG runtime config.

The checked-in Jenkins deployment path assumes a self-managed Airflow server reachable by SSH and an Airflow REST API configured for HTTP Basic authentication. Provision the server's SSH host key in the Jenkins agent `known_hosts`; host-key checking is intentionally not disabled. If the target is Amazon MWAA or another managed Airflow service, this SSH deployment/API authentication must be replaced with that service's S3/API authentication mechanism before enabling deploys.

## Runtime Credential Boundaries

- Jenkins credentials are available only while the Jenkins build is running. They do not become credentials for scheduled Airflow tasks or AI skills.
- Airflow's AWS connection (prefer the Airflow worker's IAM role) is used by Glue operators/sensors and S3 sensors. `AIRFLOW_AWS_CONN_ID` selects that configured Airflow connection.
- Glue jobs retrieve database credentials from the environment's Secrets Manager secret using the Glue execution role. Airflow does not connect to MySQL and does not need the DB password.
- Jenkins deploys the DAG files and the environment-specific `airflow_args.json`; the trigger pipeline uses the Jenkins-stored Airflow API credential to request a DAG run.
- The extract Glue job is attached to a pre-existing VPC subnet/security group. The security group and VPC routes must permit MySQL access and S3 access (normally through an S3 VPC endpoint or approved NAT path). The database host in Secrets Manager must be reachable from this network; `127.0.0.1` is not valid for a remote Glue job.

## Terraform State and Services

Terraform uses an S3 backend with a separate key per environment and S3 native state locking. The state bucket must already exist, be versioned, and be accessible to that environment's Jenkins AWS credential. This avoids trying to create the state bucket using the state it is supposed to hold.

Terraform creates environment-scoped S3 buckets, Glue roles/policies, a Glue network connection, and six Glue jobs. It does not create the VPC, subnet, routing, database, Secrets Manager secret, or Airflow server. Supply those existing resource IDs and secret name in the Jenkins config. Glue only needs `secretsmanager:GetSecretValue`; Jenkins should not read the DB secret.

## Agent-Requested Runs

Configure a second Jenkins Pipeline job with script path `devops/jenkins/jenkins_checks/TriggerJenkinsfile` and the stable job name `telecom-etl-trigger`. Its parameters are `TARGET_ENV` (`dev`, `qa`, `main`), `ETL_FLOW` (`subscriber_details`, `complaint_details`), and `ETL_STAGE` (`full`, `extract`, `transform`, `load`). Agent skills ask `Where do you want to run?` with those three environment choices, then request this Jenkins job with the selected environment, flow, and stage. Jenkins, not the skill, resolves the environment's Airflow API or AWS credential.

This requires an approved agent-to-Jenkins job trigger integration. Markdown skills cannot read Jenkins credentials or submit a Jenkins build unless the hosting agent has such a tool/connection configured. Until then, the skill must ask the question and report that the trigger integration is unavailable rather than claim it ran.

## Required Jenkins Tooling

- Jenkins plugins: Pipeline, Pipeline Utility Steps (`readJSON`), AWS Credentials, SSH Agent, and AnsiColor.
- Linux agent tools: Git, Python 3, Docker, Terraform 1.10+, AWS CLI v2, `rsync`, SSH, `curl`, and `jq`.
- Install an `apache-airflow-providers-amazon` version compatible with the Airflow version on each Airflow server.
- CI Python packages are pinned in `devops/jenkins/jenkins_checks/requirements-ci.txt`. Flake8/Pylint configuration is kept beside it. The Glue Docker base image provides Glue/PySpark/boto3 runtime libraries; the MySQL JDBC JAR is copied from `devops/jars/` and uploaded to the environment artifact bucket.

Branch deployment and API trigger are separate operations. A successful deployment does not automatically trigger an ETL run; the DAGs then run on their UTC schedules (complaints 06:00, subscriber details 08:00) or through the trigger job.
