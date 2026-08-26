import psycopg2
import sys

# Connect to database via localhost (where the AlloyDB Auth Proxy will listen)
# Default DB: postgres, user: postgres, password: your_secure_password
conn_string = "host=localhost port=5432 dbname=postgres user=postgres password=your_secure_password"

def init_db():
    try:
        conn = psycopg2.connect(conn_string)
        conn.autocommit = True
        cursor = conn.cursor()
        
        print("Enabling pgvector extension...")
        cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        
        print("Creating product_catalog table...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS product_catalog (
                id SERIAL PRIMARY KEY,
                sku VARCHAR(50) UNIQUE NOT NULL,
                gcs_uri VARCHAR(512) NOT NULL,
                brand VARCHAR(100),
                price DECIMAL(10, 2),
                category VARCHAR(50),
                gender VARCHAR(20),
                color VARCHAR(50),
                pattern VARCHAR(100),
                material VARCHAR(100),
                embedding vector(1408),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        print("Creating HNSW index for low-latency cosine similarity vector search...")
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS product_catalog_hnsw_idx 
            ON product_catalog USING hnsw (embedding vector_cosine_ops);
        """)
        
        print("Database schema successfully initialized!")
        cursor.close()
        conn.close()
    except Exception as e:
        print("Database initialization failed:", e)
        sys.exit(1)

if __name__ == "__main__":
    init_db()
