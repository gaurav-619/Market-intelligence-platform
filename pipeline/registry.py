"""Read the current MaStR release without reusing stale open-mastr SQLite data."""
import csv
from datetime import date, datetime
from pathlib import Path
import re
import shutil
import subprocess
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
_STORAGE_END = b"</EinheitStromSpeicher>"
_STORAGE_START = b"<EinheitStromSpeicher"
_OPERATOR_RE = re.compile(rb"<AnlagenbetreiberMastrNummer>([^<]+)</AnlagenbetreiberMastrNummer>")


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
        t0 = time.time()
        count = 0
        print(f"  Parsing {name}...", flush=True)
        with archive.open(name) as stream:
            for _, element in ET.iterparse(stream):
                if element.tag == tag:
                    count += 1
                    yield element
                    element.clear()
        print(f"  Finished {name}: {count:,} records in {time.time() - t0:.1f}s", flush=True)


def _detect_xml_encoding(head):
    """Detect XML byte encoding from BOM or XML declaration."""
    if head.startswith(b"\xff\xfe"):
        return "utf-16-le", 2
    if head.startswith(b"\xfe\xff"):
        return "utf-16-be", 2
    if head.startswith(b"\xef\xbb\xbf"):
        return "utf-8", 3
    if head.startswith(b"\x00<"):
        return "utf-16-be", 0
    if head.startswith(b"<\x00"):
        return "utf-16-le", 0
    return "utf-8", 0


def filtered_storage_records(archive, operators):
    """Byte-filter EinheitenStromSpeicher before XML parsing to skip non-wind batteries."""
    for name in members(archive, "EinheitenStromSpeicher"):
        t0 = time.time()
        scanned = 0
        matched = 0
        print(f"  Byte-filtering {name}...", flush=True)
        with archive.open(name) as stream:
            first_chunk = stream.read(4 * 1024 * 1024)
            encoding, bom_len = _detect_xml_encoding(first_chunk[:4])
            end_tag = _STORAGE_END.decode("ascii").encode(encoding)
            start_tag = _STORAGE_START.decode("ascii").encode(encoding)
            if encoding == "utf-8":
                op_re = _OPERATOR_RE
                operators_bytes = {op.encode("utf-8") for op in operators if op}
            else:
                # Match <AnlagenbetreiberMastrNummer>...</AnlagenbetreiberMastrNummer> in UTF-16 bytes.
                op_open = re.escape("<AnlagenbetreiberMastrNummer>".encode(encoding))
                op_close = re.escape("</AnlagenbetreiberMastrNummer>".encode(encoding))
                op_re = re.compile(op_open + rb"((?:..)+?)" + op_close, re.DOTALL)
                operators_bytes = {op.encode(encoding) for op in operators if op}
            # Align chunk boundaries to code unit width for UTF-16.
            unit_size = 2 if encoding.startswith("utf-16") else 1
            tail = first_chunk[bom_len:]
            first_read = True
            while True:
                if first_read:
                    chunk = b""
                    first_read = False
                    data = tail
                else:
                    chunk = stream.read(4 * 1024 * 1024)
                    if not chunk:
                        break
                    data = tail + chunk
                if unit_size == 2 and len(data) % 2:
                    extra = stream.read(1)
                    if extra:
                        data += extra
                parts = data.split(end_tag)
                tail = parts.pop()
                for part in parts:
                    start = part.find(start_tag)
                    if start == -1:
                        continue
                    scanned += 1
                    block = part[start:] + end_tag
                    op_match = op_re.search(block)
                    if op_match and op_match.group(1).strip() in operators_bytes:
                        matched += 1
                        yield ET.fromstring(block.decode(encoding))
        print(f"  Finished {name} ({encoding}): scanned {scanned:,}, kept {matched:,} in {time.time() - t0:.1f}s", flush=True)
        if scanned == 0:
            raise ValueError(f"No storage records found in {name} (detected encoding: {encoding})")


def extract(archive, folder):
    """Stream each XML part. Keep only actors and storage relevant to wind."""
    codes = {row.findtext("Id"): row.findtext("Wert", "").strip()
             for row in records(archive, "Katalogwerte", "Katalogwert")}

    def write_rows(filename, record_iter, operators=None):
        ids = set()
        kept = 0
        with (folder / filename).open("w", encoding="utf8", newline="") as out:
            writer = csv.DictWriter(out, FIELDS)
            writer.writeheader()
            for unit in record_iter:
                operator = unit.findtext("AnlagenbetreiberMastrNummer")
                if operators is not None and operator not in operators:
                    continue
                row = {field: unit.findtext(field) for field in FIELDS}
                for field in CODES:
                    row[field] = codes.get(row[field], row[field])
                writer.writerow(row)
                kept += 1
                if operator:
                    ids.add(operator)
        print(f"  Wrote {filename}: {kept:,} rows", flush=True)
        if not ids:
            raise ValueError(f"No operator IDs written to {filename}")
        return ids

    operators = write_rows("mastr_wind_raw.csv", records(archive, "EinheitenWind", "EinheitWind"))
    with (folder / "market_actors_raw.csv").open("w", encoding="utf8", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["MastrNummer", "Firmenname"])
        actors_kept = 0
        for actor in records(archive, "Marktakteure", "Marktakteur"):
            key = actor.findtext("MastrNummer")
            if key in operators and actor.findtext("Firmenname"):
                writer.writerow([key, actor.findtext("Firmenname")])
                actors_kept += 1
    print(f"  Wrote market_actors_raw.csv: {actors_kept:,} rows", flush=True)
    write_rows("storage_units_raw.csv", filtered_storage_records(archive, operators), operators)


def _download_with_aria2c(url, dest):
    """Use aria2c for parallel multi-connection download when installed."""
    aria2 = shutil.which("aria2c")
    if not aria2:
        return False
    cmd = [
        aria2,
        "-x", "8",
        "-s", "8",
        "-k", "10M",
        "--continue=true",
        "--max-tries=6",
        "--retry-wait=5",
        "--file-allocation=none",
        "--summary-interval=15",
        "--dir", str(dest.parent),
        "--out", dest.name,
        url,
    ]
    print(f"Downloading with aria2c (8 parallel connections): {url}", flush=True)
    t0 = time.time()
    result = subprocess.run(cmd, check=False)
    if result.returncode == 0 and dest.exists() and dest.stat().st_size > 0:
        mb = dest.stat().st_size / (1024 * 1024)
        print(f"aria2c download complete: {mb:,.1f} MB in {time.time() - t0:.1f}s", flush=True)
        return True
    print(f"aria2c exited with code {result.returncode}; falling back to Python downloader...", flush=True)
    return False


def download_archive(url, dest, max_retries=6):
    """Download the MaStR ZIP locally using aria2c if available, else requests with Range resume."""
    if _download_with_aria2c(url, dest):
        return
    report_step = 100 * 1024 * 1024  # Log progress every 100 MB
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
                next_report = ((downloaded // report_step) + 1) * report_step
                mode = "ab" if downloaded else "wb"
                with dest.open(mode) as out:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            out.write(chunk)
                            downloaded += len(chunk)
                            if downloaded >= next_report:
                                print(f"  Downloaded {downloaded / (1024 * 1024):,.0f} MB...", flush=True)
                                next_report += report_step
                print(f"Download complete: {downloaded / (1024 * 1024):,.1f} MB", flush=True)
                return
        except (requests.RequestException, OSError) as exc:
            if attempt == max_retries:
                raise
            wait = min(5 * attempt, 30)
            print(f"Download interrupted ({exc}); retrying in {wait}s ({attempt}/{max_retries})...", flush=True)
            time.sleep(wait)


def fetch_release(folder, url=None, released=None):
    if url is None or released is None:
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
