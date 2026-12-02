# Databricks notebook source
# Phase 0 reach test: can Databricks' cloud reach JPS Public InfoBanjir?
# Paste into ONE notebook cell and run. Calls JPS twice only (be polite).

import socket
import time

import requests

BASE = "https://publicinfobanjir.water.gov.my"
TESTS = {
    "station_list": BASE + "/wp-content/themes/enlighten/data/latestreadingstrendabc.json",
    "water_level_month": BASE
    + "/wp-content/themes/enlighten/query/searchresultwaterleveldtlead.php"
    + "?station=3115084_&from=01%2F10%2F2026+00%3A00&to=31%2F10%2F2026+23%3A59&datafreq=15",
}
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; floodwatch-prototype/0.1)"}

# 1. Where is this computer? (outgoing IP and country, so we know which "cloud" we tested)
try:
    ip_info = requests.get("https://ipinfo.io/json", timeout=15).json()
    print(
        "Outgoing IP:",
        ip_info.get("ip"),
        "| country:",
        ip_info.get("country"),
        "| org:",
        ip_info.get("org"),
    )
except Exception as e:  # outbound internet may be restricted on Free Edition
    print("Could not check outgoing IP:", type(e).__name__, e)

# 2. Can we resolve JPS's name? (DNS)
try:
    print("JPS resolves to:", socket.gethostbyname("publicinfobanjir.water.gov.my"))
except Exception as e:
    print("DNS failed:", type(e).__name__, e)

# 3. Call JPS and log everything needed to tell "blocked" from "slow" from "works"
for name, url in TESTS.items():
    start = time.perf_counter()
    try:
        r = requests.get(url, headers=HEADERS, timeout=45)
        body = r.content
        looks_json = body.lstrip()[:1] in (b"{", b"[")
        print(
            f"\n[{name}] status={r.status_code} | type={r.headers.get('content-type')} "
            f"| size={len(body):,} bytes | time={time.perf_counter() - start:.1f}s "
            f"| looks_json={looks_json}"
        )
        if not looks_json:
            print("First 200 chars:", body[:200])
    except Exception as e:
        print(
            f"\n[{name}] FAILED after {time.perf_counter() - start:.1f}s: {type(e).__name__}: {e}"
        )
