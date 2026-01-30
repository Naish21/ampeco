import duckdb
import polars as pl
from datetime import datetime

# Schema
sql = """
CREATE TABLE facturas(id BIGINT, "client.name" VARCHAR);
"""

con = duckdb.connect(":memory:")
con.execute(sql)

# Data
data = [{"id": 1, "client.name": "Test User"}]
df = pl.DataFrame(data)

print(f"Polars Columns: {df.columns}")
print(f"Polars Data:\n{df}")

con.register('batch_df', df)

try:
    con.execute("INSERT INTO facturas SELECT * FROM batch_df")
    print("Insert success")
except Exception as e:
    print(f"Insert failed: {e}")

res = con.execute('SELECT "client.name" FROM facturas').fetchall()
print(f"Result: {res}")
