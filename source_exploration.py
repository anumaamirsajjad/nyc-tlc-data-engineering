import pyarrow.parquet as pq #This allows us to use Parquet reading and inspection functions.
import pandas as pd

file_path = "data/sample/yellow_tripdata_2025-01.parquet"
#An absolute path might contain your personal computer's directory structure.
# A relative path makes our project more portable
parquet_file = pq.ParquetFile(file_path)
#a ParquetFile object through which we can access metadata and read records when needed.
print("Total rows:", parquet_file.metadata.num_rows)

print("Total columns:", parquet_file.metadata.num_columns)

print("Row groups:", parquet_file.metadata.num_row_groups)

print("\nSchema:")

print(parquet_file.schema_arrow)



print("\nRow Group Details:")

for i in range(parquet_file.metadata.num_row_groups):

    row_group = parquet_file.metadata.row_group(i)

    print(f"\nRow Group {i + 1}")

    print("Number of rows:", row_group.num_rows)

    print(
        "Uncompressed size (MB):",
        round(row_group.total_byte_size / (1024 ** 2), 2)
    )
    
    
    
    
    batch = next(
    parquet_file.iter_batches(batch_size=10000)
)

df = batch.to_pandas()

print("\nSample dimensions:")
print(df.shape)

print("\nFirst 5 records:")
print(df.head())

print("\nColumn data types:")
print(df.dtypes)





print("\nNull Value Profiling:")

null_counts = df.isnull().sum()

null_percentages = (null_counts / len(df)) * 100

null_report = pd.DataFrame({
    "Null_Count": null_counts,
    "Null_Percentage": null_percentages.round(2)
})

null_report = null_report.sort_values(
    by="Null_Percentage",
    ascending=False
)

print(null_report)







print("\nDate Range Profiling:")

print(
    "Earliest pickup:",
    df["tpep_pickup_datetime"].min()
)

print(
    "Latest pickup:",
    df["tpep_pickup_datetime"].max()
)

print(
    "Earliest dropoff:",
    df["tpep_dropoff_datetime"].min()
)

print(
    "Latest dropoff:",
    df["tpep_dropoff_datetime"].max()
)







start_date = pd.Timestamp("2025-01-01")
end_date = pd.Timestamp("2025-02-01")

outside_month = df[
    (df["tpep_pickup_datetime"] < start_date) |
    (df["tpep_pickup_datetime"] >= end_date)
]

print(
    "\nPickup records outside January:",
    len(outside_month)
)

print(
    "Outside month percentage:",
    round(len(outside_month) / len(df) * 100, 2)
)






invalid_timestamps = df[
    df["tpep_dropoff_datetime"] <
    df["tpep_pickup_datetime"]
]

print(
    "\nDropoff before pickup:",
    len(invalid_timestamps)
)





print("\nNumerical Data Profiling:")

numeric_columns = [
    "passenger_count",
    "trip_distance",
    "fare_amount",
    "tip_amount",
    "total_amount"
]

print(
    df[numeric_columns].describe().round(2)
)











print("\nUnusual Value Profiling:")

print(
    "Negative trip distance:",
    (df["trip_distance"] < 0).sum()
)

print(
    "Zero trip distance:",
    (df["trip_distance"] == 0).sum()
)

print(
    "Negative fare amount:",
    (df["fare_amount"] < 0).sum()
)

print(
    "Negative total amount:",
    (df["total_amount"] < 0).sum()
)

print(
    "Zero passenger count:",
    (df["passenger_count"] == 0).sum()
)

print(
    "Negative passenger count:",
    (df["passenger_count"] < 0).sum()
)











trip_duration = (
    df["tpep_dropoff_datetime"] -
    df["tpep_pickup_datetime"]
).dt.total_seconds() / 60

print("\nTrip Duration Profiling (Minutes):")

print(trip_duration.describe().round(2))

print(
    "Zero-duration trips:",
    (trip_duration == 0).sum()
)

print(
    "Trips longer than 24 hours:",
    (trip_duration > 1440).sum()
)




print("\nTaxi Zone Reference Data:")

zones_df = pd.read_csv(
    "data/sample/taxi_zone_lookup.csv"
)

print("\nReference dataset dimensions:")
print(zones_df.shape)

print("\nFirst 10 records:")
print(zones_df.head(10).to_string(index=False))

print("\nColumn data types:")
print(zones_df.dtypes)

print("\nNull values:")
print(zones_df.isnull().sum())

print("\nDuplicate Location IDs:")
print(zones_df["LocationID"].duplicated().sum())

print("\nAvailable boroughs:")
print(zones_df["Borough"].unique())





print("\nReference Records with Missing Values:")

missing_reference = zones_df[
    zones_df.isnull().any(axis=1)
]

print(missing_reference.to_string(index=False))







print("\nLocation ID Profiling:")

unmapped_pickups = df[
    ~df["PULocationID"].isin(zones_df["LocationID"])
]

unmapped_dropoffs = df[
    ~df["DOLocationID"].isin(zones_df["LocationID"])
]

print("Unmapped pickup records:", len(unmapped_pickups))

print("Unmapped dropoff records:", len(unmapped_dropoffs))

print(
    "Unmapped pickup IDs:",
    unmapped_pickups["PULocationID"].unique()
)

print(
    "Unmapped dropoff IDs:",
    unmapped_dropoffs["DOLocationID"].unique()
)