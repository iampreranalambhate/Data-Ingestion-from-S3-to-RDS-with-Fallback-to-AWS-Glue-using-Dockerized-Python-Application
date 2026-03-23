import os
import logging
import tempfile
import pandas as pd
import boto3
from botocore.exceptions import ClientError
from sqlalchemy import create_engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")

S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME")
CSV_FILE_KEY = os.getenv("CSV_FILE_KEY")

RDS_HOST = os.getenv("RDS_HOST")
RDS_PORT = os.getenv("RDS_PORT", "3306")
RDS_USER = os.getenv("RDS_USER")
RDS_PASSWORD = os.getenv("RDS_PASSWORD")
RDS_DB_NAME = os.getenv("RDS_DB_NAME")
RDS_TABLE_NAME = os.getenv("RDS_TABLE_NAME")

GLUE_DATABASE_NAME = os.getenv("GLUE_DATABASE_NAME")
GLUE_TABLE_NAME = os.getenv("GLUE_TABLE_NAME")
GLUE_S3_LOCATION = os.getenv("GLUE_S3_LOCATION")

s3_client = boto3.client("s3", region_name=AWS_REGION)
glue_client = boto3.client("glue", region_name=AWS_REGION)


def download_csv_from_s3(bucket, key):
    logging.info(f"Downloading file from S3: s3://{bucket}/{key}")
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
    s3_client.download_file(bucket, key, temp_file.name)
    logging.info(f"Downloaded file to: {temp_file.name}")
    return temp_file.name


def read_csv_to_dataframe(file_path):
    logging.info("Reading CSV into pandas DataFrame")
    df = pd.read_csv(file_path)
    logging.info(f"CSV loaded successfully. Rows: {len(df)}, Columns: {len(df.columns)}")
    logging.info(f"Columns found: {list(df.columns)}")
    return df


def upload_to_rds(df):
    logging.info("Attempting to upload data to RDS")
    connection_string = (
        f"mysql+pymysql://{RDS_USER}:{RDS_PASSWORD}@{RDS_HOST}:{RDS_PORT}/{RDS_DB_NAME}"
    )
    engine = create_engine(connection_string)
    df.to_sql(RDS_TABLE_NAME, con=engine, if_exists="append", index=False)
    logging.info("Data inserted successfully into RDS")


def ensure_glue_database(database_name):
    try:
        glue_client.get_database(Name=database_name)
        logging.info(f"Glue database '{database_name}' already exists")
    except glue_client.exceptions.EntityNotFoundException:
        logging.info(f"Glue database '{database_name}' not found. Creating it.")
        glue_client.create_database(
            DatabaseInput={"Name": database_name}
        )
        logging.info(f"Glue database '{database_name}' created successfully")


def map_pandas_dtype_to_glue(dtype):
    dtype_str = str(dtype)
    if "int" in dtype_str:
        return "int"
    elif "float" in dtype_str:
        return "double"
    elif "bool" in dtype_str:
        return "boolean"
    else:
        return "string"


def create_glue_table_from_dataframe(df, database_name, table_name, s3_location):
    columns = [
        {"Name": col.lower(), "Type": map_pandas_dtype_to_glue(df[col].dtype)}
        for col in df.columns
    ]

    try:
        glue_client.get_table(DatabaseName=database_name, Name=table_name)
        logging.info(f"Glue table '{table_name}' already exists in database '{database_name}'")
    except glue_client.exceptions.EntityNotFoundException:
        logging.info(f"Creating Glue table '{table_name}' in database '{database_name}'")
        glue_client.create_table(
            DatabaseName=database_name,
            TableInput={
                "Name": table_name,
                "TableType": "EXTERNAL_TABLE",
                "Parameters": {
                    "classification": "csv",
                    "skip.header.line.count": "1",
                    "EXTERNAL": "TRUE"
                },
                "StorageDescriptor": {
                    "Columns": columns,
                    "Location": s3_location,
                    "InputFormat": "org.apache.hadoop.mapred.TextInputFormat",
                    "OutputFormat": "org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat",
                    "SerdeInfo": {
                        "SerializationLibrary": "org.apache.hadoop.hive.serde2.lazy.LazySimpleSerDe",
                        "Parameters": {
                            "field.delim": ",",
                            "skip.header.line.count": "1"
                        }
                    }
                }
            }
        )
        logging.info("Glue table created successfully")


def fallback_to_glue(df):
    logging.warning("RDS upload failed. Falling back to AWS Glue Data Catalog")
    ensure_glue_database(GLUE_DATABASE_NAME)
    create_glue_table_from_dataframe(df, GLUE_DATABASE_NAME, GLUE_TABLE_NAME, GLUE_S3_LOCATION)
    logging.info("Fallback to Glue completed successfully")


def main():
    try:
        file_path = download_csv_from_s3(S3_BUCKET_NAME, CSV_FILE_KEY)
        df = read_csv_to_dataframe(file_path)

        try:
            upload_to_rds(df)
            logging.info("Pipeline completed through RDS path")
        except Exception as rds_error:
            logging.error(f"RDS upload failed: {str(rds_error)}")
            fallback_to_glue(df)
            logging.info("Pipeline completed through Glue fallback path")

    except Exception as e:
        logging.error(f"Pipeline failed completely: {str(e)}")
        raise


if __name__ == "__main__":
    main()