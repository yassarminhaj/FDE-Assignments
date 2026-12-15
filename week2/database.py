import dotenv
import os

import psycopg
from psycopg.rows import dict_row   

dotenv.load_dotenv()  # Load environment variables from .env file

def get_connection():
    """Return a connection to the database using the DATABASE_URL environment variable."""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise ValueError("DATABASE_URL environment variable is not set.")
    
    return psycopg.connect(database_url,row_factory=dict_row)


print(get_connection())  # Test the connection by printing it