# Architecture and Schema Diagrams

This companion page keeps the visual diagrams together under `docs/`. The project description, workflows, fact/dimension explanation, reference facts, and implementation limits are documented in the [project README](README.md). These graphs are also included directly in that README.

## Platform Architecture

```mermaid
flowchart LR
    MYSQL[(MySQL source tables)] -->|JDBC using Secrets Manager secret| EXTRACT[Glue extract]
    EXTRACT --> RAW[(S3 raw prefix)]
    DELTA[(Environment-approved delta CSVs)] --> TRANSFORM[Glue transform]
    RAW --> TRANSFORM
    TRANSFORM --> CURATED[(S3 transformed prefix)]
    CURATED --> LOAD[Glue load]
    LOAD --> FINAL[(S3 final prefix)]

    subgraph ORCHESTRATION[Apache Airflow]
        CD[Complaint DAG<br/>06:00 UTC]
        SD[Subscriber DAG<br/>08:00 UTC]
        CD --> C1[Extract] --> C2[Glue status and S3 output sensors] --> C3[Transform]
        C3 --> C4[Glue status and S3 output sensors] --> C5[Load] --> C6[Glue status and final S3 sensor]
        SD --> S1[Extract] --> S2[Glue status and S3 output sensors] --> S3[Transform]
        S3 --> S4[Glue status and S3 output sensors] --> S5[Load] --> S6[Glue status and final S3 sensor]
    end

    PR[Approved PR merge] --> JENKINS[Jenkins validation/deployment]
    JENKINS --> TERRAFORM[Terraform provisions AWS resources]
    TERRAFORM --> JOBS[Glue jobs, IAM, network]
    JENKINS -->|Scripts and JDBC JAR| ARTIFACTS[(S3 artifact bucket)]
    JENKINS -->|DAGs and environment config| AIRFLOW[Airflow server]
    AGENTS[agentic_ai instructions] -. optional configured trigger .-> TRIGGER[Jenkins ETL trigger job]
    TRIGGER -. selected flow/stage .-> AIRFLOW
    FIXTURES[__data dummy fixtures] -. local only .-> DOCKER[Docker Glue local runtime]
```

The `__data/` fixtures are local-development-only and must not be deployed to Airflow, agents, or shared/production S3. The current Jenkinsfile still has a dummy delta-data sync; remove or replace it before deployment.

## Workflow Graphs

```mermaid
flowchart TB
    subgraph COMPLAINT[Complaint details workflow]
        CE[Extract COMPLAINT, SUBSCRIBER, STAFF]
        CT[Transform latest complaint and join subscriber/staff names]
        CL[Load transformed CSV objects to final]
        CE --> CT --> CL
    end
    subgraph SUBSCRIBER[Subscriber details workflow]
        SE[Extract source and lookup tables]
        ST[Join subscriber to address, city, country, and plans; keep latest subscriber]
        SL[Load transformed CSV objects to final]
        SE --> ST --> SL
    end
```

## Logical Source Schema

Edges below describe logical joins. They do not assert that every relationship is enforced by foreign-key constraints in the source database.

```mermaid
erDiagram
    COUNTRY ||--o{ CITY : contains
    CITY ||--o{ ADDRESS : contains
    ADDRESS ||--o{ SUBSCRIBER : used_by
    ADDRESS ||--o{ STAFF : used_by
    PREPAID_PLAN ||--o{ SUBSCRIBER : selected_as
    POSTPAID_PLAN ||--o{ SUBSCRIBER : selected_as
    PREPAID_PLAN ||--o{ STAFF : selected_as
    POSTPAID_PLAN ||--o{ STAFF : selected_as
    SUBSCRIBER ||--o{ COMPLAINT : raises
    STAFF ||--o{ COMPLAINT : handles

    COUNTRY {
        string country_id PK
        string country_name
    }
    CITY {
        string city_id PK
        string city_name
        string country_id FK
    }
    ADDRESS {
        string add_id PK
        string street
        string ct_id FK
    }
    PREPAID_PLAN {
        string prepaid_plan_id PK
        string prepaid_plan_description
        decimal prepaid_plan_amount
    }
    POSTPAID_PLAN {
        string postpaid_plan_id PK
        string postpaid_plan_description
        decimal postpaid_plan_amount
    }
    SUBSCRIBER {
        int subscriber_id PK
        string subscriber_name
        string subscriber_mob
        string subscriber_email
        string subscriber_address_id FK
        string subscriber_active_flag
        string subscriber_prepaid_plan_id FK
        string subscriber_postpaid_plan_id FK
        timestamp subscriber_sys_cre_date
        timestamp subscriber_sys_upd_date
    }
    STAFF {
        int staff_id PK
        string staff_name
        string staff_mob
        string staff_email
        string staff_address_id FK
        string staff_prepaid_plan_id FK
        string staff_postpaid_plan_id FK
        string staff_active_flag
        timestamp staff_sys_cre_date
        timestamp staff_sys_upd_date
    }
    COMPLAINT {
        int complaint_id PK
        int subscriber_id FK
        string complaint_regarding
        string complaint_description
        string complaint_status
        int staff_id FK
        timestamp complaint_sys_cre_date
        timestamp complaint_sys_upd_date
    }
```

The source PDF image uses alternate short names such as `sid` and `cmp_id`. The repository SQL uses normalized names such as `subscriber_id` and `complaint_id`; some delta transforms map short-form names into those normalized names. Confirm exact names against the target MySQL schema.

## Fact and Dimension Summary

| Role | Grain | Current physical representation |
| --- | --- | --- |
| Complaint fact candidate | One latest row per `complaint_id` | Flattened `complaint_details` CSV; no additive numeric measure or surrogate dimension keys |
| Subscriber dimension-like snapshot | One latest row per `subscriber_id` | Flattened `subscriber_details` CSV; latest-row selection, not SCD Type 2 |
| Subscriber, staff, location, plan dimensions | Descriptive lookup/profile attributes | Joined into flattened outputs; no separate `dim_*` tables |
| Date dimension | Calendar attributes from complaint timestamps | Not built; source timestamps remain output attributes |

These are analytical roles inferred from the source model and transformations. The repo has two DAGs and six Glue jobs, not a deployed physical star-schema warehouse.
