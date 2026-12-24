"""
pipeline/run_pipeline.py
Orchestrates the full data pipeline.
- run_tier1(): Official data (MaStR, PLZ)
- run_tier2(): Company sources (press releases, RAG, LLM extraction)
- run_all(): Both tiers in sequence
"""

from datetime import date
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import duckdb
import yaml

from pipeline.load import (DB_PATH, init_db, restore_primary_keys, load_wind_plants,
                           load_storage_units, link_storage_to_wind, log_pipeline_run)
from pipeline.fetch_tier1 import load_plz_lookup
from pipeline.parse import parse_wind_plants, parse_storage_units
from pipeline.aggregate import build_snapshots, aggregate_bess
from pipeline.registry import current_release, fetch_release


def apply_release(conn, raw_dir, released, storage_only=False):
    previous = conn.execute("SELECT MAX(snapshot_date) FROM snapshots").fetchone()[0]
    if released > date.today() or (previous and released < previous):
        raise ValueError(f"Invalid registry date {released}, previous snapshot {previous}")
    if not storage_only:
        load_plz_lookup(conn)
        wind = parse_wind_plants(raw_dir)
        if (not {"planned", "operating"}.issubset(wind.betriebs_status)
                or not wind.operator_name_resolved.any() or wind.nettonennleistung_mw.sum() <= 0):
            raise ValueError("Incomplete wind data or missing operator registry")
        load_wind_plants(wind, conn)
        build_snapshots(conn, released)
        national = conn.execute("""
            SELECT planned_count, planned_mw FROM snapshots
            WHERE bundesland_code = 'DE' AND snapshot_date = ?
        """, [released]).fetchone()
        planned = wind[wind.betriebs_status == "planned"]
        if (not national or national[0] != len(planned)
                or abs(national[1] - planned.nettonennleistung_mw.sum()) > 0.01):
            raise ValueError("Planned capacity does not reconcile with the national snapshot")

    load_storage_units(parse_storage_units(raw_dir), conn)
    stats = link_storage_to_wind(conn)
    if stats["colocated_operating_mw"] <= 0:
        raise ValueError("No operating storage matches")
    # The deployed warehouse only serves wind-linked batteries.
    conn.execute("DELETE FROM storage_units WHERE co_located_wind IS NOT TRUE")
    aggregate_bess(conn)
    log_pipeline_run(conn, "run_bess" if storage_only else "run_tier1",
                     stats["matched_storage"], "mastr_storage" if storage_only else "mastr_wind",
                     "success", f"MaStR release {released}, strict operator ID and postal code")


def refresh(storage_only=False, db_path=DB_PATH):
    """Publish only a complete release, leaving the last good database on failure."""
    target = Path(db_path).resolve()
    target.parent.mkdir(exist_ok=True, parents=True)
    url, released = current_release()
    if target.exists() and not storage_only:
        with duckdb.connect(str(target), read_only=True) as conn:
            has_snapshots = conn.execute(
                "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'snapshots'"
            ).fetchone()[0]
            previous = conn.execute("SELECT MAX(snapshot_date) FROM snapshots").fetchone()[0] if has_snapshots else None
        if previous and released <= previous:
            print(f"MaStR release {released} is already loaded (latest snapshot {previous}); skipping download.")
            return
    with TemporaryDirectory(dir=target.parent) as tmp:
        folder = Path(tmp)
        fetch_release(folder, url=url, released=released)
        staged = folder / target.name
        if target.exists():
            if Path(str(target) + ".wal").exists():
                raise RuntimeError("Close the active DuckDB writer before refreshing")
            shutil.copy2(target, staged)
        else:
            init_db(staged)
        with duckdb.connect(str(staged)) as conn:
            restore_primary_keys(conn)
            apply_release(conn, folder, released, storage_only)
        staged.replace(target)
    print(f"Published MaStR release {released}")


def run_tier1():
    refresh()


def run_tier2():
    """Run all Tier 2 pipeline steps: discover, download, chunk, embed, extract."""
    from pipeline.fetch_tier2 import discover_new_documents, download_document
    from pipeline.rag import process_document_for_rag
    from pipeline.extract_claims import extract_claims_from_document

    conn = duckdb.connect("db/wind_intelligence.duckdb")

    with open("config/tier2_sources.yaml") as f:
        config = yaml.safe_load(f)

    for source in config["sources"]:
        print(f"\nProcessing {source['company']}...")

        try:
            new_docs = discover_new_documents(source)
            print(f"Found {len(new_docs)} new documents")
        except Exception as e:
            print(f"Discovery failed: {e}")
            continue

        for doc in new_docs:
            try:
                doc = download_document(doc)
                if doc is None:
                    continue

                chunk_count = process_document_for_rag(doc, conn)
                print(f"Stored {chunk_count} chunks")

                claims = extract_claims_from_document(doc, conn)
                print(f"Extracted {len(claims)} claims")

            except Exception as e:
                print(f"Failed processing {doc.get('url')}: {e}")

    conn.close()


def run_bess():
    refresh(storage_only=True)


def run_all():
    """Run both Tier 1 and Tier 2 pipelines."""
    print("=== Tier 1: Official Data ===")
    run_tier1()
    print("\n=== Tier 2: Company Sources ===")
    run_tier2()
    print("\n=== Pipeline complete ===")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "tier1":
        run_tier1()
    elif len(sys.argv) > 1 and sys.argv[1] == "tier2":
        run_tier2()
    elif len(sys.argv) > 1 and sys.argv[1] == "bess":
        run_bess()
    else:
        run_all()
