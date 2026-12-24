"""Read the current MaStR release without reusing stale open-mastr SQLite data."""
import csv
from datetime import date, datetime
from pathlib import Path
import re
import time
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import requests


INDEX = "https://www.marktstammdatenregister.de/MaStR/Datendownload"
EXPORT = r"https://download\.marktstammdatenregister\.de/Gesamtdatenexport_(\d{8})_\d+\.\d+\.zip"
FIELDS = """EinheitMastrNummer DatumLetzteAktualisierung AnlagenbetreiberMastrNummer
Bundesland Postleitzahl Registrierungsdatum GeplantesInbetriebnahmedatum
Inbetriebnahmedatum EinheitBetriebsstatus Energietraeger NameStromerzeugungseinheit
Bruttoleistung Nettonennleistung WindAnLandOderAufSee Batterietechnologie""".split()
CODES = {"Bundesland", "Energietraeger", "EinheitBetriebsstatus",
         "WindAnLandOderAufSee", "Batterietechnologie"}


def current_release():
    response = requests.get(INDEX, timeout=45)
    response.raise_for_status()
    link = max(re.finditer(EXPORT, response.text), key=lambda m: m[1], default=None)
    if not link:
        raise ValueError("No dated current MaStR release found")
    released = datetime.strptime(link[1], "%Y%m%d").date()
    if not 0 <= (date.today() - released).days <= 30:
        raise ValueError(f"Unexpected registry date {released}")
    return link[0], released


def members(archive, table):
    names = [n for n in archive.namelist() if re.fullmatch(rf"{table}(?:_\d+)?\.xml", n)]
    if not names:
        raise ValueError(f"Missing MaStR table {table}")
    return names


def records(archive, table, tag):
    for name in members(archive, table):
        with archive.open(name) as stream:
            for _, element in ET.iterparse(stream):
                if element.tag == tag:
                    yield element
                    element.clear()


def extract(archive, folder):
    """Stream each XML part. Keep only actors and storage relevant to wind."""
    codes = {row.findtext("Id"): row.findtext("Wert", "").strip()
             for row in records(archive, "Katalogwerte", "Katalogwert")}

    def units(table, tag, filename, operators=None):
        ids = set()
        with (folder / filename).open("w", encoding="utf8", newline="") as out:
            writer = csv.DictWriter(out, FIELDS)
            writer.writeheader()
            for unit in records(archive, table, tag):
                operator = unit.findtext("AnlagenbetreiberMastrNummer")
                if operators is not None and operator not in operators:
                    continue
                row = {field: unit.findtext(field) for field in FIELDS}
                for field in CODES:
                    row[field] = codes.get(row[field], row[field])
                writer.writerow(row)
                if operator:
                    ids.add(operator)
        if not ids:
            raise ValueError(f"No operator IDs in {table}")
        return ids

    operators = units("EinheitenWind", "EinheitWind", "mastr_wind_raw.csv")
    with (folder / "market_actors_raw.csv").open("w", encoding="utf8", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["MastrNummer", "Firmenname"])
        for actor in records(archive, "Marktakteure", "Marktakteur"):
            key = actor.findtext("MastrNummer")
            if key in operators and actor.findtext("Firmenname"):
                writer.writerow([key, actor.findtext("Firmenname")])
    units("EinheitenStromSpeicher", "EinheitStromSpeicher", "storage_units_raw.csv", operators)


def download_archive(url, dest, max_retries=6):
    """Download the MaStR ZIP locally with HTTP Range resume and retry on dropped connections."""
    for attempt in range(1, max_retries + 1):
        downloaded = dest.stat().st_size if dest.exists() else 0
        headers = {"Range": f"bytes={downloaded}-"} if downloaded else {}
        try:
            with requests.get(url, headers=headers, stream=True, timeout=(30, 120)) as response:
                if downloaded and response.status_code == 200:
                    # Server ignored Range header; restart cleanly.
                    downloaded = 0
                elif response.status_code == 416:
                    # Already completely downloaded.
                    return
                else:
                    response.raise_for_status()
                mode = "ab" if downloaded else "wb"
                with dest.open(mode) as out:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            out.write(chunk)
                return
        except (requests.RequestException, OSError) as exc:
            if attempt == max_retries:
                raise
            wait = min(5 * attempt, 30)
            print(f"Download interrupted ({exc}); retrying in {wait}s ({attempt}/{max_retries})...", flush=True)
            time.sleep(wait)


def fetch_release(folder):
    url, released = current_release()
    print(f"Reading {url}", flush=True)
    archive_path = Path(folder) / "mastr_export.zip"
    download_archive(url, archive_path)
    try:
        # ZIP verifies each member's CRC at EOF when read from local disk.
        with ZipFile(archive_path) as archive:
            extract(archive, Path(folder))
    finally:
        archive_path.unlink(missing_ok=True)
    return released
