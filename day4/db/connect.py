"""Database connection helper for the fde_db database."""

import os

import psycopg

#read the database connection string from the .env file
from dotenv import load_dotenv

load_dotenv()

db_connect_env = os.getenv("DB_CONNECT_ENV")

#connect to the database
conn = psycopg.connect(db_connect_env)
print("Connected to the database successfully.")