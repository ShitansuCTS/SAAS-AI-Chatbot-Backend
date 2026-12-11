# import os

# import psycopg
# from dotenv import load_dotenv

# load_dotenv()


# def get_db_connection():
#     database_url = os.getenv("DATABASE_URL")

#     if database_url:
#         return psycopg.connect(database_url)

#     return psycopg.connect(
#         host=os.getenv("DB_HOST"),
#         port=os.getenv("DB_PORT"),
#         dbname=os.getenv("DB_NAME"),
#         user=os.getenv("DB_USER"),
#         password=os.getenv("DB_PASSWORD")
#     )




import os
from threading import Lock

from dotenv import load_dotenv
from psycopg.conninfo import make_conninfo 
from psycopg_pool import ConnectionPool

load_dotenv()

# One shared pool for the application
_pool = None
_pool_lock = Lock()


def get_db_connection():
    global _pool

    # Initialize the pool only once
    if _pool is None:
        with _pool_lock:
            if _pool is None: 

                database_url = os.getenv("DATABASE_URL")

                if database_url:
                    conninfo = database_url
                else:
                    conninfo = make_conninfo(
                        host=os.getenv("DB_HOST"),
                        port=os.getenv("DB_PORT"),
                        dbname=os.getenv("DB_NAME"),
                        user=os.getenv("DB_USER"),
                        password=os.getenv("DB_PASSWORD")
                    )

                _pool = ConnectionPool(
                    conninfo=conninfo,
                    min_size=1,
                    max_size=10,
                    open=False
                )

                _pool.open(wait=True)

    # Borrow a connection and return it to the pool afterward
    return _pool.connection()