# Refuels - Operator Licence Data Pipeline

## About the project

The goal of this project is to build a pipeline that automatically retrieves operator licence data from the UK government website, processes it and stores it in a database.

For this project I decided to use Python, PostgreSQL, Docker and GitHub Actions. I wanted to keep the solution relatively simple while making sure that it could be reproduced, tested and eventually deployed to a cloud environment.

## Architecture

```
Government API
      |
      v
Discover CSV files
      |
      v
Check for a new release
      |
      v
Download CSV files
      |
      v
Validate and transform data
      |
      v
PostgreSQL
```

The pipeline is divided into different Python modules:

- `extract.py`: discovers and downloads the CSV files.
- `transform.py`: validates and transforms the data.
- `database.py`: handles database connections and ingestion.
- `config.py`: handles environment variables.
- `pipeline.py`: puts everything together.

I chose PostgreSQL mainly because of its support for transactions and bulk data ingestion using COPY. It is also easy to set up locally with Docker and is a technology I am already familiar with.

## How to run the project

The only requirements to run the pipeline are Docker, Docker Compose and an internet connection.

Clone the repository:

```bash
git clone https://github.com/giancoianni/refuels-assessment.git
cd refuels-assessment
```

Create the environment file:

```bash
cp .env.example .env
```

Change the database password in `.env` if needed.

Start the database:

```bash
docker compose up -d db
```

Build the pipeline image:

```bash
docker compose build pipeline
```

Run the pipeline:

```bash
docker compose run --rm pipeline
```

The first execution should download and process all eight regional CSV files. Running the pipeline again without a new release should result in the following message:

```
Release already processed. Nothing to do.
```

The database uses a Docker volume, so the data is not lost when the containers are stopped.

Depending on your Docker installation, you might need to run these commands with `sudo`.

## Understanding the data

Before implementing the pipeline I spent some time exploring the CSV files to understand their structure.

One of the first things I noticed was that licence numbers were repeated quite a lot. This is because an operator licence can be associated with multiple directors, transport managers and operating centres. There were also some completely identical rows.

This was particularly important for calculating the number of specified vehicles. Simply summing the `VehiclesSpecified` column would result in double-counting vehicles.

I also checked whether repeated licence numbers had consistent values for attributes such as licence status, licence type and vehicle counts.

Based on this, I decided to keep two separate tables for the data.

### Database tables

**raw_operator_licences**

Contains all the records from the original CSV files. I wanted to preserve this data in case other attributes are needed for future analysis.

**operator_licences**

Contains one row per unique licence number, with the attributes needed for the requested calculation.

**processed_releases**

Keeps track of which releases have been processed, when they were processed, the resulting row counts and information about the source files.

## Identifying and processing new releases

The source data is available through the government's open data portal:

https://www.data.gov.uk/dataset/2a67d1ee-8f1b-43a3-8bc6-e8772d162a3c/traffic-commissioners-goods-and-public-service-vehicle-operator-licence-records

Instead of hardcoding the eight CSV download URLs, I used the CKAN API to discover them dynamically.

The pipeline then makes HTTP HEAD requests to retrieve metadata about each file without having to download its contents.

I use the file version identifiers (or ETags when version identifiers are unavailable) to generate a SHA-256 hash representing the entire release.

If this identifier matches the latest successfully processed release in the database, there is no need to download the files again.

I also noticed that the regional files from the same release had very similar modification timestamps. Based on this observation, I added a configurable tolerance of one hour between these timestamps to reduce the possibility of processing files from different releases.

This is an assumption based on the behaviour of the source, not a guarantee provided by the publisher.

When a new release is detected, the pipeline downloads the files, validates the data and replaces the previous snapshot.

I went with full snapshot replacement rather than incremental updates because the source already provides complete datasets, and the amount of data is relatively manageable. It also makes handling records that disappear between releases much easier.

## Results

The following results correspond to the release published on 30 November 2026, based on the source file modification timestamps.

| Metric | Result |
|---|---:|
| Regional CSV files | 8 |
| Raw database rows | 179,920 |
| Unique licences | 69,038 |
| Goods vehicle licences | 63,999 |
| Valid goods vehicle licences | 63,517 |
| Specified vehicles under valid goods licences | 378,763 |

These results were obtained during the initial data exploration and later reproduced through both local and Docker-based pipeline executions.

### SQL queries

Total number of raw records:

```sql
SELECT COUNT(*)
FROM raw_operator_licences;
```

Total number of unique licences:

```sql
SELECT COUNT(*)
FROM operator_licences;
```

Total number of specified vehicles under valid goods licences:

```sql
SELECT SUM(vehicles_specified)
FROM operator_licences
WHERE is_goods_licence = TRUE
  AND licence_status = 'lsts_valid';
```

To access the database:

```bash
docker compose exec db psql -U refuels -d refuels
```

### Some notes about the HGV calculation

I used licence numbers starting with `O` to identify goods vehicle licences, based on the numbering convention observed in the dataset. Licence numbers starting with `P` correspond to public service vehicle licences.

For the status, I only considered licences with the value `lsts_valid`. This excludes suspended and curtailed licences.

I also used the number of specified vehicles rather than the number of authorised vehicles, since the authorised number represents how many vehicles the operator is allowed to operate.

One limitation here is that the dataset does not contain individual vehicle weights, so it is not possible to verify whether every specified vehicle is actually above 3.5 tonnes.

Therefore, I used the number of specified vehicles under valid goods licences as the closest available approximation of the requested HGV total.

## Error handling and data validation

I wanted to make sure that if something goes wrong during an execution, the pipeline does not silently continue with incomplete or incorrect data.

Some of the conditions that cause the pipeline to fail are:

- Missing or duplicated regional files.
- Inconsistent release timestamps.
- Empty datasets.
- Missing required columns or values.
- Invalid vehicle counts.
- Conflicting attributes for the same licence number.
- Download or database errors.

When an exception occurs, the pipeline exits with a non-zero exit code.

Another important decision was to perform the database ingestion within a single transaction. If something fails during ingestion, the transaction is rolled back and the previous successfully processed data remains available.

The release is only recorded as successfully processed if the ingestion succeeds.

I also added a basic freshness check. Even if the pipeline is running successfully every day, that does not necessarily mean that the source data is up to date. Currently, a warning is printed if the source data is older than 14 days. This threshold can be configured through an environment variable.

## Environment variables and secrets

The application is configured through environment variables rather than hardcoding database credentials and source configuration.

The available variables are documented in `.env.example`.

| Variable | Purpose |
|---|---|
| POSTGRES_HOST | Database hostname |
| POSTGRES_PORT | Database port |
| POSTGRES_DB | Database name |
| POSTGRES_USER | Database username |
| POSTGRES_PASSWORD | Database password |
| API_URL | CKAN API endpoint |
| DATASET_ID | Government dataset identifier |
| HTTP_TIMEOUT | Metadata request timeout |
| DOWNLOAD_TIMEOUT | Download request timeout |
| RELEASE_TOLERANCE_SECONDS | Regional timestamp tolerance |
| MAX_DATA_AGE_DAYS | Freshness warning threshold |

For local development, credentials are stored in `.env`, which is excluded from Git and from the Docker build context.

For the CI workflow, I use temporary database credentials that only exist for testing purposes.

In a production environment on Azure, I would store the actual credentials in Azure Key Vault and use a managed identity to allow the application to retrieve the required secrets.

For authentication between GitHub Actions and Azure, I would use OpenID Connect instead of storing long-lived Azure credentials in GitHub.

## Testing and GitHub Actions

I implemented automated tests using Pytest.

There are currently 16 tests covering:

- Regional resource discovery.
- Release identification.
- Data validation.
- Licence deduplication.
- Vehicle aggregation.
- Database transaction rollback.

The rollback test deliberately attempts to insert invalid data into PostgreSQL and checks whether the previous snapshot is still intact afterwards.

To run the unit tests locally:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -v
```

To also run the database integration test, start a separate test database:

```bash
POSTGRES_PORT=5433 docker compose -p refuels-test up -d db
```

Make sure that this test database uses the credentials configured in your local `.env`, and then run:

```bash
RUN_DB_TESTS=1 python -m pytest -v
```

The integration test should only be executed against a dedicated test database, as it replaces existing data with synthetic records.

I also created a GitHub Actions workflow that runs whenever changes are pushed to main or a pull request targeting main is created.

The workflow starts a temporary PostgreSQL database, installs the dependencies, runs all the tests and builds the Docker image.

I decided not to download the actual government data during CI because I wanted the tests to be fast and independent of the availability of the external data source.

## Scheduling the pipeline

Considering that Refuels uses Azure, I would deploy the pipeline as an Azure Container Apps Job.

The Docker image could be stored in Azure Container Registry, while the database could be hosted using Azure Database for PostgreSQL.

```
Azure Container Registry
          |
          v
Azure Container Apps Job
          |
          |-- Government API
          |-- Azure Key Vault
          |-- PostgreSQL
          |-- Azure Monitor
```

Although the dataset is updated weekly, I would schedule the pipeline to run once a day.

For example, using the following cron expression:

```
0 6 * * *
```

This would execute the job every day at 06:00 UTC.

Since the pipeline already checks whether a new release exists before downloading the files, running it daily should not introduce much unnecessary processing.

I think this is simpler than introducing an orchestration tool like Airflow for a single pipeline.

I would use Azure Monitor and Log Analytics to monitor executions and configure alerts for failures or outdated data.

The Azure infrastructure itself has not been deployed as part of this assessment.

## Adapting the pipeline to Snowflake

One of the reasons I separated the extraction, transformation and database logic into different modules was to make changing the database easier.

If I were to use Snowflake instead of PostgreSQL, most of the extraction and release identification logic could remain the same.

The main changes would be:

- Replace Psycopg with the Snowflake Python Connector.
- Configure the Snowflake account, warehouse, database, schema and role through environment variables.
- Upload the downloaded CSV files to an internal stage or an external stage using Azure Blob Storage.
- Use COPY INTO to load the files into staging tables.
- Validate and transform the staged data before replacing the current snapshot.
- Update the release tracking table only after successful ingestion.

I would use Snowflake's VARIANT data type for the file metadata, instead of PostgreSQL's JSONB.

For publishing the new snapshot, I would use an explicit transaction with DML operations such as DELETE and INSERT, keeping table creation and other DDL operations separate from that transaction.

I would also keep the explicit validation logic, since standard Snowflake tables do not enforce primary key and unique constraints in the same way as PostgreSQL.

Considering that this is a relatively small periodic batch workload, I would initially use a small warehouse with automatic suspension to avoid unnecessary costs.

This is the approach I would take for a Snowflake implementation, although it has not been implemented or tested here.

## Possible improvements

Considering the time available for the assessment, I wanted to prioritise having a working pipeline that was tested and easy to reproduce rather than implementing a complete production environment.

Some things I would improve given more time are:

- Prevent multiple pipeline executions from running simultaneously.
- Prevent older source releases from replacing newer ones.
- Implement automatic retries for temporary network errors.
- Improve logging and monitoring.
- Add more extensive schema validation for individual CSV files.
- Manage the Azure infrastructure using Terraform or Bicep.
- Extend the CI workflow to automatically deploy the application.

For now, I think the current implementation provides a good starting point that can be extended depending on the actual production requirements.