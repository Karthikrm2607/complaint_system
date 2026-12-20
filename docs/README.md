# Telecom Data Warehouse ETL

This repository implements two telecom data pipelines. Each reads source tables from MySQL, combines the current extract with environment-managed delta CSV inputs, creates a flattened CSV dataset with AWS Glue, and publishes the result to Amazon S3. Apache Airflow coordinates each workflow. Terraform provisions AWS resources, while Jenkins validates and deploys reviewed changes.

This repository currently contains six Glue jobs, two Airflow DAGs and two flattened outputs. It uses Python/PySpark on AWS Glue, a MySQL source over JDBC, AWS services, Terraform, Jenkins, Airflow, and the project instructions in `agentic_ai/`.

## Start Here

- **New to the project:** read [Workflows](#workflows), then [Data Model](#data-model), then follow one DAG and its three Glue scripts.
- **Developers:** inspect `glue_scripts/`, `orchestration_airflow/`, and their job arguments in `devops/terraform/glue.tf`.
- **Platform/solution architects:** review [Architecture](#architecture), [Security and deployment](#security-and-deployment), and [Reference alignment](#reference-alignment).

## Architecture

```text
MySQL source tables                         Environment-provided delta CSV files
        |                                               |
        +-----------------------+-----------------------+
                                v
                    AWS Glue extract (JDBC)
                                |
                     S3 raw/<workflow>/
                                |
        AWS Glue transform: normalize, join, deduplicate
                                |
                 S3 transformed/<workflow>/
                                |
             AWS Glue load: copy verified output
                                |
                    S3 final/<workflow>/

Airflow DAG: start -> Glue job -> Glue status sensor -> S3 output sensor
                              (repeat for extract, transform, load)

Git PR merged into dev / qa / main
          -> Jenkins checks and deploys matching environment
          -> Terraform: S3, IAM, Glue network connection, six Glue jobs
          -> S3: scripts, JDBC JAR and environment-managed ETL inputs
          -> SSH: DAG definitions and environment config to Airflow
```

Airflow runs complaints daily at 06:00 UTC and subscriber details at 08:00 UTC. Airflow waits for each Glue job to finish and checks for output part files before starting the next stage. A failed job, timeout, or missing expected output stops that DAG run.

## Workflows

| Workflow | DAG ID | Source tables | Output |
| --- | --- | --- | --- |
| Complaint details | `telecom_complaint_details_etl` | `COMPLAINT`, `SUBSCRIBER`, `STAFF` | `transformed/complaint_details/`, copied to `final/complaint_details/` |
| Subscriber details | `telecom_subscriber_details_etl` | `COUNTRY`, `CITY`, `ADDRESS`, `STAFF`, `POSTPAID_PLAN`, `PREPAID_PLAN`, `COMPLAINT`, `SUBSCRIBER` | `transformed/subscriber_details/`, copied to `final/subscriber_details/` |

Each workflow has three Glue jobs: extract, transform, and load. Therefore, the current project has **two workflows, two DAGs, and six Glue jobs**. Load currently copies S3 objects from the transformed prefix to the final prefix; it does not load a relational warehouse table.

### Complaint flow

1. Extract the complaint, subscriber and staff tables from MySQL to the workflow's raw S3 prefix.
2. Transform unions historical and delta complaint/subscriber/staff records. It keeps the latest complaint per complaint ID using update time and stable tie-break fields, selects latest subscriber and staff reference rows, and left-joins their names.
3. Load copies the transformed complaint CSV part files to the final prefix.

### Subscriber flow

1. Extract the configured reference and transactional source tables to the subscriber raw prefix.
2. Transform joins subscriber records to address, city, country and prepaid/postpaid plan lookups. It combines historical and delta subscriber/address data, then keeps the latest row per subscriber ID.
3. Load copies the transformed subscriber CSV part files to the final prefix.

Both transforms use Spark DataFrames and write headered CSV output. The ETL does not currently build a dimensional warehouse with surrogate keys, separate physical dimension tables, SCD Type 2 history, or calendar dimensions.

## Data Model

The PDFs `00.EDWA.pdf` and `00.EDWA_User_Guide.pdf`, along with the repository's historical SQL/schema reference files, describe a telecom operational model and a later denormalized reporting layer. They do **not** define a deployed physical star schema in this repository. The following fact/dimension classification is the clearest analytical interpretation of the entities and outputs.

### Fact candidate: complaint

| Item | Definition |
| --- | --- |
| Business event | A customer complaint and its lifecycle/status |
| Grain | One latest retained row per `complaint_id` in the current transformed output |
| Natural identifier | Complaint ID (`cmp_id` in the PDF source DDL; `complaint_id` in the transformed output) |
| Dimension references | Subscriber ID, staff ID, complaint creation/update dates; complaint subject/status are descriptive attributes |
| Measures | No additive numeric measure is currently emitted. Complaint count can be derived by counting rows; response duration would need an explicitly defined calculation |
| Physical implementation today | Flattened CSV at `transformed/complaint_details/`, copied to `final/complaint_details/` |

Calling this a **fact candidate** describes its event grain and analytical role. It is not currently a database table named `fact_complaint` and it has no surrogate dimension keys.

### Dimension-like output: subscriber snapshot

| Item | Definition |
| --- | --- |
| Business subject | Current subscriber profile, contact, location and subscribed plan details |
| Grain | One latest retained row per subscriber ID in the current transformed output |
| Natural identifier | Subscriber ID (`sid` in the PDF source DDL; `subscriber_id` in the transformed output) |
| Descriptive attributes | Name, phone, email, address, city, country, active flag, prepaid/postpaid plan descriptions and amounts |
| Measures | None explicitly modeled. Plan amounts are source attributes and are not aggregated in this pipeline |
| Physical implementation today | Flattened CSV at `transformed/subscriber_details/`, copied to `final/subscriber_details/` |

The output is **dimension-like** because it describes a subscriber at a point in time. The current deduplication keeps a latest row; it does not retain a full slowly changing dimension history.

### Logical dimensions from the source model

| Logical dimension | Source entities/attributes | Current status |
| --- | --- | --- |
| Subscriber | `SUBSCRIBER`: ID, name, contact, active flag and plan/address references | Flattened into subscriber details and complaint details; no standalone dimension table |
| Staff | `STAFF`: staff ID/name and source staff attributes | Latest staff name is joined into complaint details; no standalone dimension table |
| Location | `ADDRESS`, `CITY`, `COUNTRY` | Joined into subscriber details; no standalone dimension table |
| Plan | `PLAN_PREPAID` and `PLAN_POSTPAID` in the PDF DDL; plan ID, description and amount | Joined into subscriber details; no standalone dimension table |
| Date | Derived from complaint creation/update timestamps | Not built; no calendar table or date key |

An architect extending this into a conventional star schema could materialize `dim_subscriber`, `dim_staff`, `dim_location`, `dim_plan`, and `dim_date`, then load `fact_complaint` with foreign keys. That would be a new design and migration, not a description of current deployed behavior.

## Data Movement and Transformations

| Stage | Reads | Writes / effect | Main work |
| --- | --- | --- | --- |
| Extract | MySQL tables over JDBC; credentials from AWS Secrets Manager | `s3://<data-bucket>/raw/<workflow>/<table>/` | Reads each allow-listed table and writes CSV with headers |
| Transform | Raw CSV plus environment-provided CSV inputs under `s3://<data-bucket>/delta/` | `s3://<data-bucket>/transformed/<workflow>/` | Lowercases columns, maps source names, unions base/delta rows, resolves latest rows, joins lookup data |
| Load | Transformed output prefix | `s3://<data-bucket>/final/<workflow>/` | Copies the generated CSV objects and fails when no objects are found |

Jenkins publishes the six Glue Python scripts and MySQL JDBC JAR to the environment artifact bucket. The project uses PySpark/AWS Glue, boto3, Airflow core operators plus Amazon provider Glue/S3 operators and sensors, Terraform's AWS provider, the Docker Glue local runtime, and Jenkins Pipeline steps. CI uses Black, Flake8 and Pylint.

### Development Fixtures

`__data/` contains sample/dummy data for local development only. It must not be copied into Airflow or `agentic_ai/`, and it must not be published to a shared or production S3 bucket. Real environment delta inputs must be supplied through an approved environment-specific process; they are not defined by these sample files.

There is currently a mismatch to resolve before deployment: `devops/jenkins/Jenkinsfile` still syncs `__data/delta_data/` to the configured S3 delta prefix. That command contradicts the development-only rule above and should be removed or replaced with the approved real-input publishing process. `devops/docker/Dockerfile` and `docker-compose.yml` include/mount local fixtures for the local development runtime only; that is not an Airflow or agent deployment path.

## Reference Alignment

The two PDFs are design/user-guide references, not the runtime specification for this repository. They describe an older EDWA design with PostgreSQL 12.5 and an EMR-oriented stack including Hadoop, Spark, HBase, ZooKeeper, Hive, Hue and Phoenix. This repository uses Spark through AWS Glue, but does not deploy EMR, Hadoop, HBase, ZooKeeper, Hive, Hue or Phoenix. The PDFs give broad historical project scale figures of about 300 source tables and 340 jobs; those are **not** counts for this repository. The guide's cluster setup and Hive/reporting steps are reference context only.

There is schema/version drift between those documents and this repo. The PDF DDL calls the plan tables `PLAN_PREPAID` and `PLAN_POSTPAID`, and uses short source columns such as `sid` and `cmp_id`. Current workflow config lists `PREPAID_PLAN` and `POSTPAID_PLAN`; transforms map source-style and normalized names. The PDFs describe PostgreSQL while this repo's Glue extraction config uses the MySQL JDBC driver. Confirm table and column names against the actual deployed MySQL schema before running. Do not use the PDF table totals or platform diagram as a claim about this repo's runtime.

## Security and Deployment

Jenkins selects environment values from its Secret File credentials and AWS Credentials bindings; there should be no environment-specific passwords or access keys in Git. Glue obtains database credentials from Secrets Manager through its execution role. Airflow uses its configured AWS connection (preferably an instance/task IAM role) to start and inspect Glue jobs and check S3. Agent skills do not read Jenkins credentials; they request a run through the separately configured `telecom-etl-trigger` Jenkins job.

The deployment pipeline is [devops/jenkins/Jenkinsfile](../devops/jenkins/Jenkinsfile). **A direct push to `dev`, `qa`, or `main` is rejected for deployment.** Jenkins must be configured to start this deployment job for approved PR merges only; the repository pipeline additionally requires a merge commit on those target branches. Configure protected branches, required PR reviews, and merge-commit-only policy. Squash/rebase merges will not pass this guard. Jenkins configuration/webhooks live outside Git and must be set to avoid starting this job for ordinary feature-branch pushes.

PR validation runs Black, Flake8, Pylint, Terraform format/validate and a Docker image build. After an approved merge to a deployment branch, Jenkins applies Terraform with that environment's credentials, publishes scripts/JAR and syncs the DAGs/config to a self-managed Airflow server over SSH. Delta inputs must come from the environment-approved process, not `__data/`. The deployment config template is [devops/deployment-config.example.json](../devops/deployment-config.example.json); required credentials and infrastructure are in [devops/DEPLOYMENT.md](../devops/DEPLOYMENT.md). Terraform expects an existing state bucket, VPC, subnet, security groups, database, Secrets Manager secret and Airflow host; it does not create those prerequisites.

The Jenkins pipeline uses try/catch handling for deployment failures and rethrows errors so builds remain failed. Python Glue functions log actionable failures and rethrow; Spark sessions are stopped in `finally` blocks. Terraform has no try/catch language construct, so it uses input validation/preconditions and Jenkins fails fast on Terraform errors. Dockerfile/Compose are declarative formats with no try/catch; build and runtime errors are surfaced as failed Docker/Jenkins commands.

## Repository Map

```text
.
|-- agentic_ai/                         # Agent roles and skills; no embedded AWS credentials
|-- __data/                             # Local development fixtures only; not deployable input
|   |-- delta_data/                     # Dummy delta CSV samples for local runs
|   `-- history_data/                   # Local historical/schema reference material
|-- devops/
|   |-- deployment-config.example.json  # Safe shape/template for Jenkins secret files
|   |-- DEPLOYMENT.md                   # Jenkins credentials and external prerequisites
|   |-- docker/                         # Glue local runtime image and Compose config
|   |-- jars/                           # MySQL Connector/J for Glue JDBC extraction
|   |-- jenkins/
|   |   |-- Jenkinsfile                 # PR validation and guarded environment deployment
|   |   `-- jenkins_checks/              # CI dependencies, Flake8/Pylint config, ETL trigger pipeline
|   `-- terraform/                      # S3, IAM, Glue connection and six Glue jobs
|-- glue_scripts/
|   |-- complaint_details/              # Complaint extract, transform and load scripts/configs
|   `-- subscriber_details/             # Subscriber extract, transform and load scripts/configs
|-- orchestration_airflow/
|   |-- airflow_args.json               # Placeholder template; deploy environment config from Jenkins
|   |-- complaint_details_dag.py        # 06:00 UTC complaint DAG
|   `-- subscriber_details_dag.py       # 08:00 UTC subscriber DAG
`-- README.md
```

The Airflow DAG source is in `orchestration_airflow/`, not under `devops/`. Agent and skill instructions are in `agentic_ai/`; they do not contain the development fixtures. Jenkins currently has the fixture-sync mismatch described above, so its deployment behavior must be corrected before the stated data boundary is enforced.

## Business Use Cases

- Give customer-service teams a consolidated subscriber contact, active status, location and plan view.
- Analyze complaint volume and status by subscriber, staff member, subject and time after downstream reporting adds the needed aggregations.
- Identify locations or plan cohorts with elevated complaints once those dimensions and complaint counts are modeled in a BI layer.
- Support operational extracts for reconciliation and historical-versus-delta change review.

This repo prepares datasets; it does not currently calculate churn, revenue, ARPU, SLA duration, network quality, or customer sentiment. Those outcomes need additional source measures, business rules and reporting models.
