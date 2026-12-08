import json

from ingestion.logger import (
    configure_logging,
    set_run_context,
    clear_run_context
)

from ingestion.manifest import (
    generate_run_id,
    get_utc_timestamp,
    create_manifest,
    save_manifest_locally
)


# Configure structured logging.
configure_logging()


# Define test execution parameters.
dataset = "yellow"
year = 2025
month = 1

run_id = generate_run_id()

started_at = get_utc_timestamp()


# Establish the execution context.
context_token = set_run_context(
    run_id,
    dataset,
    year,
    month
)


try:

    # Create a simulated failure manifest.
    manifest = create_manifest(
        run_id=run_id,
        dataset=dataset,
        year=year,
        month=month,
        started_at=started_at,
        status="FAILED",
        error_message="Simulated network failure"
    )

    # Identify this record as a test.
    manifest["run_type"] = "LOCAL_FALLBACK_TEST"

    # Save the manifest locally.
    manifest_path = save_manifest_locally(
        manifest
    )

    # Verify that the final file exists.
    assert manifest_path.is_file()

    # Read the saved JSON file.
    with open(
        manifest_path,
        "r",
        encoding="utf-8"
    ) as file:

        saved_manifest = json.load(file)

    # Verify that all saved data matches.
    assert saved_manifest == manifest

    # Verify that no temporary file remains.
    assert not manifest_path.with_suffix(
        ".json.part"
    ).exists()

    print("\nLOCAL MANIFEST TEST PASSED!")

    print(f"Run ID: {run_id}")

    print(f"Manifest path: {manifest_path}")

    print(f"Status: {saved_manifest['status']}")


finally:

    # Restore the previous execution context.
    clear_run_context(context_token)