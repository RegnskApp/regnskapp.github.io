import os
import time
import json
import jwt
import requests
import datetime
import gzip
import csv
from io import StringIO

# =========================
# ENVIRONMENT VARIABLES
# =========================
ISSUER_ID = os.environ["ASC_ISSUER_ID"]
KEY_ID = os.environ["ASC_KEY_ID"]
PRIVATE_KEY = os.environ["ASC_PRIVATE_KEY"].replace("\\n", "\n")
VENDOR_NUMBER = os.environ["ASC_VENDOR_NUMBER"]

# =========================
# BASELINE (TOTALS UP TO "YESTERDAY" BEFORE THIS HISTORY RESTART)
# =========================
BASELINE_TOTAL_UNITS_ALL_TIME = 867

BASELINE_TOTAL_PER_COUNTRY = {
    "United States": 307,
    "Norway": 96,
    "China mainland": 49,
    "Canada": 28,
    "India": 26,
    "United Kingdom": 26,
    "Germany": 24,
    "Italy": 23,
    "Australia": 16,
    "France": 16,
    "Japan": 16,
    "Taiwan": 15,
    "Spain": 14,
    "Netherlands": 13,
    "Singapore": 11,
    "Hong Kong": 10,
    "Malaysia": 8,
    "Mexico": 8,
    "Saudi Arabia": 8,
    "Ukraine": 8,
    "Greece": 7,
    "Philippines": 7,
    "Sweden": 7,
    "Turkey": 7,
    "Austria": 5,
    "Brazil": 5,
    "Poland": 5,
    "Portugal": 5,
    "Thailand": 5,
    "United Arab Emirates": 5,
    "Bulgaria": 4,
    "Cambodia": 4,
    "Colombia": 4,
    "Denmark": 4,
    "Israel": 4,
    "South Africa": 4,
    "Albania": 3,
    "Cyprus": 3,
    "Ghana": 3,
    "Hungary": 3,
    "Indonesia": 3,
    "Ireland": 3,
    "Korea, Republic of": 3,
    "New Zealand": 3,
    "Qatar": 3,
    "Romania": 3,
    "Russia": 3,
    "Argentina": 2,
    "Belgium": 2,
    "Dominican Republic": 2,
    "Egypt": 2,
    "Honduras": 2,
    "Oman": 2,
    "Peru": 2,
    "Switzerland": 2,
    "Vietnam": 2,
    "Armenia": 1,
    "Botswana": 1,
    "Ecuador": 1,
    "Estonia": 1,
    "Guatemala": 1,
    "Latvia": 1,
    "Lebanon": 1,
    "Luxembourg": 1,
    "Macau": 1,
    "Morocco": 1,
    "Nigeria": 1,
    "Serbia": 1,
}

# =========================
# ONLY COUNT "DOWNLOADS" (APP UNITS)
# =========================
DOWNLOAD_PRODUCT_TYPES = {
    "1", "1F", "1T", "1E", "1EP", "1EU", "1-B",
    "F1", "F1-B",
}

# =========================
# PRODUCT TYPE LABELS (readable skipped output)
# =========================
PRODUCT_TYPE_LABELS = {
    "1":   "App (iOS/iPadOS/visionOS/watchOS)",
    "1F":  "App (Universal, excl. tvOS)",
    "1T":  "App (tvOS)",
    "1E":  "App (Custom iOS app)",
    "1EP": "App (Custom iPadOS app)",
    "1EU": "App (Custom universal app)",
    "1-B": "App Bundle (iOS/iPadOS/visionOS)",
    "F1":  "App (Mac)",
    "F1-B":"App Bundle (Mac)",
    "3":   "Redownload",
    "3F":  "Redownload (Universal, excl. tvOS)",
    "7":   "Update",
    "7F":  "Update (Universal, excl. tvOS)",
    "7T":  "Update (tvOS)",
    "IA1": "In-App Purchase",
    "IA9": "In-App Subscription",
    "IAY": "Auto-Renewable Subscription",
    "FI1": "In-App Purchase (Mac)",
}

def label_product_type(code: str) -> str:
    code = (code or "").strip()
    if not code:
        return "BLANK – (Unknown/Blank Product Type)"
    desc = PRODUCT_TYPE_LABELS.get(code)
    return f"{code} – {desc}" if desc else f"{code} – (Unknown Product Type)"

# =========================
# COUNTRY CODE -> NAME
# =========================
COUNTRY_CODES = {
    "US": "United States",
    "NO": "Norway",
    "CN": "China mainland",
    "CA": "Canada",
    "CL": "Chile",
    "GB": "United Kingdom",
    "IN": "India",
    "DE": "Germany",
    "IT": "Italy",
    "AU": "Australia",
    "FR": "France",
    "JP": "Japan",
    "ES": "Spain",
    "TW": "Taiwan",
    "NL": "Netherlands",
    "SG": "Singapore",
    "HK": "Hong Kong",
    "MY": "Malaysia",
    "MX": "Mexico",
    "SA": "Saudi Arabia",
    "UA": "Ukraine",
    "GR": "Greece",
    "PH": "Philippines",
    "SE": "Sweden",
    "TR": "Turkey",
    "AT": "Austria",
    "BR": "Brazil",
    "TH": "Thailand",
    "AE": "United Arab Emirates",
    "BG": "Bulgaria",
    "KH": "Cambodia",
    "CO": "Colombia",
    "DK": "Denmark",
    "IL": "Israel",
    "PL": "Poland",
    "PT": "Portugal",
    "ZA": "South Africa",
    "AL": "Albania",
    "CY": "Cyprus",
    "GH": "Ghana",
    "HU": "Hungary",
    "ID": "Indonesia",
    "KR": "Korea, Republic of",
    "NZ": "New Zealand",
    "QA": "Qatar",
    "RO": "Romania",
    "RU": "Russia",
    "AR": "Argentina",
    "BE": "Belgium",
    "DO": "Dominican Republic",
    "EG": "Egypt",
    "HN": "Honduras",
    "IE": "Ireland",
    "OM": "Oman",
    "PE": "Peru",
    "CH": "Switzerland",
    "VN": "Vietnam",
    "AM": "Armenia",
    "BW": "Botswana",
    "EC": "Ecuador",
    "EE": "Estonia",
    "GT": "Guatemala",
    "LV": "Latvia",
    "LB": "Lebanon",
    "LU": "Luxembourg",
    "MO": "Macau",
    "MA": "Morocco",
    "NG": "Nigeria",
    "RS": "Serbia",
    "KW": "Kuwait",
    "IQ": "Iraq",
    "DZ": "Algeria",
    "JO": "Jordan",
    "TN": "Tunisia",
    "YE": "Yemen",
    "LY": "Libya",
    "MR": "Mauritania",
    "KE": "Kenya",
    "ME": "Montenegro",
    "LK": "Sri Lanka",
    "BH": "Bahrain",
    "FI": "Finland",
    "BN": "Brunei",
    "SN": "Senegal",
    "GE": "Georgia",
    "PK": "Pakistan",
    "BJ": "Benin",
    "BO": "Bolivia",
    "MK": "North Macedonia",
    "ML": "Mali",
    "MM": "Myanmar",
    "MZ": "Mozambique",
    "PA": "Panama",
    "VE": "Venezuela",
    "ZW": "Zimbabwe"
}

# =========================
# CREATE JWT TOKEN
# =========================
def create_token():
    return jwt.encode(
        {
            "iss": ISSUER_ID,
            "exp": int(time.time()) + 1200,
            "aud": "appstoreconnect-v1",
        },
        PRIVATE_KEY,
        algorithm="ES256",
        headers={"kid": KEY_ID},
    )

HISTORY = "data/asc_history.json"
APP_ID = "6743946348"


def pending_dates(days, today, *, backfill=False):
    """Check the last seven dates, then cycle through older gaps without starving them."""
    recorded = [datetime.date.fromisoformat(row["report_date"]) for row in days]
    seen = set(recorded)
    if not seen or len(seen) != len(recorded):
        raise ValueError("Expected a non-empty history with unique dates")
    start = max(min(seen), today - datetime.timedelta(days=365))
    missing = [today - datetime.timedelta(days=n) for n in range(1, (today-start).days+1)
               if today - datetime.timedelta(days=n) not in seen]
    # Check each older gap once per week. There may be no report for a day without sales.
    return [day.isoformat() for day in missing if
            backfill or (today-day).days <= 7 or day.weekday() == today.weekday()]


def fetch_report(session, day):
    response = session.get(
        "https://api.appstoreconnect.apple.com/v1/salesReports",
        headers={"Authorization": f"Bearer {create_token()}"},
        params={
            "filter[reportDate]": day,
            "filter[reportType]": "SALES",
            "filter[frequency]": "DAILY",
            "filter[reportSubType]": "SUMMARY",
            "filter[vendorNumber]": VENDOR_NUMBER,
        },
        timeout=(10, 40),
    )
    if response.status_code == 404:
        # Distinguish known empty responses from a bad URL or an unknown API error.
        detail = response.text.casefold()
        if "there were no sales for the date specified" in detail:
            print(f"{day}: Apple reported no sales. No entry added.")
            return None
        if "report is not available" in detail:
            print(f"{day}: Report not available yet. Will retry.")
            return None
    if response.status_code != 200:
        raise RuntimeError(f"Apple HTTP {response.status_code}")
    raw = response.content
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    return parse_report(day, raw.decode("utf-8-sig"))


class NegativeUnits(ValueError):
    """Hold the entire date for review without rejecting other daily reports."""


def parse_report(day, sales_report_text):
    total_units_today = 0
    downloads_by_country_code = {}
    downloads_by_device = {}

    skipped_readable = {}
    negative_rows = []

    tsv_io = StringIO(sales_report_text)
    reader = csv.DictReader(tsv_io, delimiter="\t")
    required = {"Product Type Identifier", "Units", "Country Code", "Device", "Apple Identifier"}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError(f"Unexpected columns for {day}")

    found_rows = False
    for row in reader:
        found_rows = True
        if (row.get("Apple Identifier") or "").strip() != APP_ID:
            continue
        report_date = (row.get("Begin Date") or "").strip()
        if report_date and report_date != day and datetime.datetime.strptime(report_date, "%m/%d/%Y").date().isoformat() != day:
            raise ValueError(f"Wrong report date for {day}")
        product_type = (row.get("Product Type Identifier") or "").strip()
        units = int(row["Units"])

        country_code = (row.get("Country Code") or "").strip() or "UNKNOWN"
        device = (row.get("Device") or "").strip() or "UNKNOWN"

        if units < 0:
            negative_rows.append(units)
            continue

        # Count only downloads/app units
        if product_type in DOWNLOAD_PRODUCT_TYPES:
            total_units_today += units
            downloads_by_country_code[country_code] = downloads_by_country_code.get(country_code, 0) + units
            downloads_by_device[device] = downloads_by_device.get(device, 0) + units
        else:
            if units != 0:
                key = label_product_type(product_type)
                skipped_readable[key] = skipped_readable.get(key, 0) + units

    if not found_rows:
        raise ValueError(f"Empty sales report on {day}")

    if negative_rows:
        raise NegativeUnits(f"{len(negative_rows)} negative row(s), sum {sum(negative_rows)}")

    # Integrity check: totals must match breakdown sums
    sum_by_country = sum(int(v) for v in downloads_by_country_code.values())
    sum_by_device = sum(int(v) for v in downloads_by_device.values())
    if total_units_today != sum_by_country or total_units_today != sum_by_device:
        print("INTEGRITY CHECK FAILED: Totals do not match breakdown sums. No update written.")
        print(f"  total_units_today={total_units_today}")
        print(f"  sum_by_country={sum_by_country}")
        print(f"  sum_by_device={sum_by_device}")
        raise ValueError(f"Invalid breakdown on {day}")

    # =========================
    # DAGENS ENTRY
    # =========================
    return {
        "report_date": day,
        "total_units": total_units_today,
        "sales_by_country": downloads_by_country_code,
        "sales_by_device": downloads_by_device,
        "skipped_units_by_product_type": dict(sorted(skipped_readable.items(), key=lambda x: -abs(x[1]))),
    }



def recalculate(history):
    sum_days_units = sum(int(d.get("total_units", 0)) for d in history["days"])
    history["total_units_all_time"] = BASELINE_TOTAL_UNITS_ALL_TIME + sum_days_units

    # Per country: baseline + sum(days.sales_by_country)
    total_per_country = dict(BASELINE_TOTAL_PER_COUNTRY)  # copy
    for d in history["days"]:
        per_cc = d.get("sales_by_country", {}) or {}
        for cc, units in per_cc.items():
            country_name = COUNTRY_CODES.get(cc, cc)
            total_per_country[country_name] = total_per_country.get(country_name, 0) + int(units)

    history["total_per_country"] = dict(sorted(total_per_country.items(), key=lambda x: -x[1]))

    # NEW: number of countries with at least 1 download
    history["total_country_downloaded_all_time"] = sum(1 for _, v in history["total_per_country"].items() if int(v) > 0)

    history["days"].sort(key=lambda d: d["report_date"])
    history["last_data_update"] = history["days"][-1]["report_date"]


def main():
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    with open(HISTORY, encoding="utf-8") as f:
        history = json.load(f)
    today = datetime.datetime.now(datetime.timezone.utc).date()
    dates = pending_dates(history["days"], today,
                          backfill=os.getenv("ASC_BACKFILL") == "true")
    checked = 0
    unavailable = 0
    added = 0
    held = []
    errors = []
    with requests.Session() as session:
        retry = Retry(total=2, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504],
                      allowed_methods={"GET"}, raise_on_status=False)
        session.mount("https://", HTTPAdapter(max_retries=retry))
        for day in dates:
            checked += 1
            try:
                entry = fetch_report(session, day)
            except NegativeUnits as error:
                held.append(day)
                print(f"::warning::Apple report {day} held for review ({error}). "
                      "No data recorded for this date.")
                continue
            except (ValueError, RuntimeError, OSError, EOFError, csv.Error) as error:
                print(f"::error::Sales report {day}: {error}")
                errors.append(day)
                if isinstance(error, (RuntimeError, requests.RequestException)):
                    break
                continue
            if entry is None:
                unavailable += 1
                continue
            history["days"].append(entry)
            added += 1
            print(f"{day}: {entry['total_units']} downloads")
    if added:
        recalculate(history)
        with open(HISTORY + ".tmp", "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)
        os.replace(HISTORY + ".tmp", HISTORY)
    print(f"Checked {checked}/{len(dates)} candidate dates. Added {added} reports. "
          f"No report: {unavailable}. Held: {len(held)}. Total: {history['total_units_all_time']}")
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
            print("### App Store Connect", file=out)
            print(f"Checked {checked}/{len(dates)} dates · Imported {added} · "
                  f"No report {unavailable} · Held {len(held)} · Errors {len(errors)}", file=out)
            print(f"\nTotal first-time downloads: **{history['total_units_all_time']}**", file=out)
            if held:
                print("\n**Excluded due to negative units:** " + ", ".join(held), file=out)
            if errors:
                print("\n**Errors:** " + ", ".join(errors), file=out)
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
