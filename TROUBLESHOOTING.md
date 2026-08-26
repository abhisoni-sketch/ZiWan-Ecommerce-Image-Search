# 🩺 Troubleshooting & Frequently Asked Questions

### 1. `psycopg2.OperationalError: could not connect to server`
* **Cause:** AlloyDB / PostgreSQL instance is not reachable from local machine.
* **Fix:** Use the AlloyDB Auth Proxy or test in simulation mode with SQLite/mock responses:
  ```bash
  export DB_CONN="host=127.0.0.1 port=5432 dbname=postgres user=postgres password=your_password"
  ```

### 2. `google.api_core.exceptions.InvalidArgument: Dimension mismatch`
* **Cause:** Trying to search a 3072-dimension vector against a 768-dimension ScaNN index.
* **Fix:** Ensure Matryoshka slicing (`query_vector[:768]`) is enabled in `adk_agents.py` when using Pipeline Option 5.

### 3. `Spanner not initialized inside agents`
* **Cause:** Google Cloud Spanner client library missing or credentials not set.
* **Fix:** Run `gcloud auth application-default login` and install `google-cloud-spanner`.
