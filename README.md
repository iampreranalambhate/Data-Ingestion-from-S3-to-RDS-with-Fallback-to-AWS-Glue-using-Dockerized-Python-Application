#  Data Ingestion from S3 to RDS with Fallback to AWS Glue using Dockerized Python Application

This project demonstrates how to build a **Dockerized Python data pipeline** that automates reading data from **Amazon S3**, pushing it to an **Amazon RDS MySQL** database, and automatically falling back to **AWS Glue** if the RDS upload fails.

The goal of this project was to integrate multiple AWS services into a seamless data ingestion workflow — packaged inside a **Docker container** for portability and ease of deployment.



##  Architecture

```
User / Developer
      ↓
Docker Container (Python App)
      ↓
Read CSV from Amazon S3
      ↓
Try → Push to Amazon RDS (MySQL)
      ↓ (on failure)
Fallback → AWS Glue Data Catalog
           (Register table + S3 location)

```

```
S3 Bucket (students.csv)
      ↓
Dockerized Python App (boto3 + pandas + SQLAlchemy)
      ↓                          ↓ (fallback)
Amazon RDS MySQL            AWS Glue Data Catalog
(mydb.students table)       (Glue DB + Table + S3 location)
```

![architecture_dia](images/architecture_dia.png)



##  AWS Services Used

| Service       | Purpose                                                        |
|---------------|----------------------------------------------------------------|
| Amazon S3     | Stores the source CSV file (`students.csv`)                    |
| Amazon RDS    | Target MySQL-compatible database for ingested data             |
| AWS Glue      | Fallback data catalog if RDS upload fails                      |
| Amazon EC2    | Hosts the Docker container running the Python application      |
| AWS IAM       | Role-based access control for S3, RDS, and Glue operations     |
| Docker        | Packages and runs the Python data pipeline application         |



##  Project Implementation

### 1️. IAM User Setup

An IAM user (`s3-rds-glue-user`) was created with programmatic access and the necessary permissions to interact with S3, RDS, and AWS Glue.

- **User name:** `s3-rds-glue-user`
- **Console sign-in URL:** `https://083777493386.signin.aws.amazon.com/console`
- **Status:** User created successfully 

![IAM User Created](images/AIM_user_created.png)

---

### 2️. Infrastructure Setup

#### EC2 Instance

An EC2 instance (`Data_Ingestion`) was launched to host and run the Dockerized Python application.

- **Instance ID:** `i-060612c99d78dc2cd`
- **Public IPv4:** `52.8.33.134`
- **Region / AZ:** `us-west-1` (N. California)
- **Security Groups:** `sg_rds`, `sg_backend`, `sg_proxy`

![EC2 Instance Connect](images/instance_created.png)

#### RDS Database

An RDS MySQL instance (`mydatabase`) was created as the primary data target.

- **Engine:** MySQL Community
- **Class:** `db.t4g.micro`
- **Region:** `us-west-1c`
- **Status:** Available 

![RDS Instance Created](images/RDS_created.png)

---

### 3️. S3 Bucket & CSV Upload

An S3 bucket (`integration-data-bucket`) was created and a CSV file (`students.csv`) was uploaded as the data source for the pipeline.

| Setting        | Value                        |
|----------------|------------------------------|
| Bucket Name    | `integration-data-bucket`    |
| File Uploaded  | `students.csv`               |
| File Size      | 70.0 B                       |
| Upload Status  | Succeeded                    |

![S3 Bucket Created and File Uploaded](images/S3_created%20and%20_file_upload.png)

---

### 4️. MySQL Database & Table Setup

The RDS instance was connected via MySQL CLI from the EC2 instance. A database and table were created to store the incoming student data.

```sql
CREATE DATABASE mydb;
USE mydb;

CREATE TABLE students (
    id   INT,
    name VARCHAR(50)
);
```

![MySQL Table Created](images/MYSQL_table.png)

---

### 5️. Python Application & Dockerfile

#### Python Script (`main.py`)

The script performs the following steps:
1. Reads `students.csv` from the S3 bucket using `boto3`
2. Parses it using `pandas`
3. Attempts to upload the data to the RDS MySQL database using `SQLAlchemy` + `PyMySQL`
4. If RDS upload fails → Falls back to creating a table in **AWS Glue Data Catalog** and registering the S3 location

#### Dockerfile

```dockerfile
FROM python:3.9
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py .
CMD ["python", "main.py"]
```

#### Requirements (`requirements.txt`)

```
boto3
pandas
sqlalchemy
pymysql
```

---

### 6️. Docker Image Build

The Docker image was built on the EC2 instance using the project Dockerfile.

```bash
docker build -t s3-rds-glue-app .
```

- **Build Status:** FINISHED  (10/10 steps)
- **Image Name:** `s3-rds-glue-app`
- **Tag:** `latest`
- **Image Size:** 1.28 GB
- **Image ID:** `854ed8f1ff8f`

![Docker Build Output](images/docker_build_glue.png)

![Docker Images List](images/docker_images.png)

---

### 7️. Container Run & Data Ingestion

The container was run with environment variables passed via `.env` file containing AWS credentials and configuration parameters.

```bash
docker run --env-file .env s3-rds-glue-app
```

**Container Logs:**
```
Reading CSV from S3...
 CSV loaded
Trying to upload data to RDS...
 Data uploaded to RDS
```

![Container Run - Data Successfully Uploaded](images/successfully_record_saves_1.png)

---

### 8️. Data Validation in RDS

After the container run, the data was verified in the RDS MySQL database using a `SELECT` query.

```sql
USE mydb;
SELECT * FROM students;
```

**Result — 5 rows inserted successfully:**

| id | name    |
|----|---------|
| 1  | Prerana |
| 2  | Sarthak |
| 3  | Janhavi |
| 4  | Umesh   |
| 5  | Alpana  |

![Records Saved in RDS MySQL](images/successfully_record_saves_2.png)



##  Data Flow Summary

```
students.csv  →  Amazon S3 (integration-data-bucket)
                    ↓
          Dockerized Python App (EC2)
          [boto3 reads CSV → pandas parses]
                    ↓
          SQLAlchemy → PyMySQL → RDS MySQL
          (INSERT INTO mydb.students)
                    ↓ (on failure only)
          AWS Glue Data Catalog
          (Create DB + Table + Register S3 path)
```



##  Configuration Parameters

| Parameter          | Value / Description                          |
|--------------------|----------------------------------------------|
| S3 Bucket Name     | `integration-data-bucket`                    |
| CSV File Key       | `students.csv`                               |
| RDS Endpoint       | `mydatabase.cveic6ya0ri0.us-west-1.rds.amazonaws.com` |
| RDS Username       | `admin`                                      |
| RDS DB Name        | `mydb`                                       |
| RDS Table Name     | `students`                                   |
| Glue DB Name       | Configured as fallback target                |
| AWS Region         | `us-west-1`                                  |



##  Challenges & Fixes

| Challenge                                  | Fix Applied                                                       |
|--------------------------------------------|-------------------------------------------------------------------|
| Docker image size was large (~1.28 GB)     | Accepted for Python 3.9 base; slim image can be used to optimize  |
| Python 3.9 deprecation warning from boto3  | Noted for future upgrade to Python 3.10+                          |
| RDS connection from container              | Passed RDS endpoint and credentials via `.env` file               |
| Security group configuration               | Ensured EC2 security group allowed outbound access to RDS port 3306 |
| CSV parsing with pandas                    | Used `StringIO` to parse S3 object stream directly into DataFrame |



##  Conclusion

This project successfully demonstrated a **cloud-native data ingestion pipeline** using AWS services and Docker:

- A **Python script** reads a CSV from **S3**, processes it with `pandas`, and inserts it into **Amazon RDS MySQL** using `SQLAlchemy`.
- The application is fully **containerized with Docker**, making it portable and easy to deploy on any EC2 instance.
- An **automatic Glue fallback** ensures data is never lost if the RDS target is unavailable — registering it in the **AWS Glue Data Catalog** instead.
- All **5 student records** were successfully inserted into the RDS MySQL database, validated via a direct SQL query.

This hands-on project builds practical skills in **data pipeline engineering**, **AWS service integration**, and **Docker-based application deployment**.



##  Author

**Prerana Lambhate**  
Cloud & DevOps Learner

📧 Email: preranalambhate@gmail.com  
🔗 LinkedIn: https://in.linkedin.com/in/prerana-lambhate-  
🌐 Portfolio: https://www.techprerana.cloud  
✍️ Medium: https://medium.com/@preranalambhate
