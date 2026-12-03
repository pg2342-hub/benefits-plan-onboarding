"""Download the public inputs and turn them into small committed files.

SBC PDFs -> data/sbc_text/<id>.txt (pdftotext -layout) and data/sbc_pdf/<id>.pdf
Form 5500 + Schedule A (DOL bulk datasets) -> data/f5500/health_insured_<year>.csv
plus data/f5500/columns_<year>.json so the column names are on record.
"""
import csv, io, json, subprocess, sys, zipfile, hashlib, pathlib, urllib.request
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
UA = {"User-Agent": "benefits-plan-onboarding (public data fetch)"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def fetch_sbcs(cfg):
    manifest = []
    for s in cfg["sbcs"]:
        pdf = ROOT / "data/sbc_pdf" / f"{s['id']}.pdf"
        try:
            data = get(s["url"])
        except Exception as e:  # keep going, record the failure
            manifest.append({**s, "ok": False, "error": str(e)})
            continue
        pdf.write_bytes(data)
        txt = ROOT / "data/sbc_text" / f"{s['id']}.txt"
        if not data[:5] == b"%PDF-":
            manifest.append({**s, "ok": False, "error": "not a PDF: " + data[:80].decode("latin-1")})
            continue
        subprocess.run(["pdftotext", "-layout", str(pdf), str(txt)], check=True)
        manifest.append({**s, "ok": True, "sha256": hashlib.sha256(data).hexdigest(),
                         "bytes": len(data), "chars": len(txt.read_text(errors="ignore"))})
    (ROOT / "data/sbc_manifest.json").write_text(json.dumps(manifest, indent=1))
    print(json.dumps(manifest, indent=1))


def read_zip_csv(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    name = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="latin-1"))


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def fetch_5500(cfg):
    c = cfg["f5500"]; year = c["year"]; base = c["base"].format(year=year)
    main_url, sch_a_url = [base + f.format(year=year) for f in c["files"]]
    cols = {}
    plans = {}
    for row in read_zip_csv(get(main_url)):
        cols.setdefault("main", list(row.keys()))
        codes = (row.get("TYPE_WELFARE_BNFT_CODE") or "")
        if "4A" not in codes:  # 4A = health (other than vision/dental)
            continue
        plans[row["ACK_ID"]] = {
            "ack_id": row["ACK_ID"],
            "ein": row.get("SPONS_DFE_EIN"),
            "sponsor": row.get("SPONSOR_DFE_NAME"),
            "plan_name": row.get("PLAN_NAME"),
            "plan_num": row.get("SPONS_DFE_PN"),
            "state": row.get("SPONS_DFE_MAIL_US_STATE"),
            "business_code": row.get("BUSINESS_CODE"),
            "plan_year_begin": row.get("FORM_PLAN_YEAR_BEGIN_DATE"),
            "participants_boy": fnum(row.get("TOT_PARTCP_BOY_CNT")),
            "active_participants": fnum(row.get("TOT_ACTIVE_PARTCP_CNT")),
        }
    out = {}
    for row in read_zip_csv(get(sch_a_url)):
        cols.setdefault("sch_a", list(row.keys()))
        p = plans.get(row.get("ACK_ID"))
        if not p or (row.get("WLFR_BNFT_HEALTH_IND") or "").strip() not in ("1", "Y", "y", "true"):
            continue
        exp_prem = fnum(row.get("WLFR_TOT_EARNED_PREM_AMT"))   # line 9a(3): experience-rated earned premium
        nonexp_prem = fnum(row.get("WLFR_TOT_CHARGES_PAID_AMT"))  # line 10a: non-experience-rated premiums paid
        o = out.setdefault(p["ack_id"], {**p, "carriers": set(), "premium": 0.0, "exp_premium": 0.0,
                                         "incurred_claims": 0.0, "retention": 0.0, "broker_comm": 0.0,
                                         "broker_fees": 0.0, "covered_eoy": 0.0})
        o["carriers"].add((row.get("INS_CARRIER_NAME") or "").strip())
        o["premium"] += exp_prem + nonexp_prem
        o["exp_premium"] += exp_prem
        o["incurred_claims"] += fnum(row.get("WLFR_INCURRED_CLAIM_AMT"))  # line 9b(3), experience-rated only
        o["retention"] += fnum(row.get("WLFR_RET_TOT_AMT"))
        o["broker_comm"] += fnum(row.get("INS_BROKER_COMM_TOT_AMT"))
        o["broker_fees"] += fnum(row.get("INS_BROKER_FEES_TOT_AMT"))
        o["covered_eoy"] += fnum(row.get("INS_PRSN_COVERED_EOY_CNT"))
    (ROOT / f"data/f5500/columns_{year}.json").write_text(json.dumps(cols, indent=1))
    path = ROOT / f"data/f5500/health_insured_{year}.csv"
    keys = ["ack_id", "ein", "sponsor", "plan_name", "plan_num", "state", "business_code", "plan_year_begin",
            "participants_boy", "active_participants", "carriers", "premium", "exp_premium",
            "incurred_claims", "retention", "broker_comm", "broker_fees", "covered_eoy"]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
        for o in out.values():
            if o["premium"] <= 0:
                continue
            o["carriers"] = "; ".join(sorted(x for x in o["carriers"] if x))
            w.writerow({k: o[k] for k in keys})
    print(f"{len(plans)} health plans in Form 5500 {year}; {len(out)} with insured health Schedule A -> {path}")


if __name__ == "__main__":
    cfg = yaml.safe_load((ROOT / "sources.yml").read_text())
    for d in ("data/sbc_pdf", "data/sbc_text", "data/f5500"):
        (ROOT / d).mkdir(parents=True, exist_ok=True)
    what = sys.argv[1:] or ["sbc", "5500"]
    import traceback
    log = []
    for name, fn in (("sbc", fetch_sbcs), ("5500", fetch_5500)):
        if name in what:
            try:
                fn(cfg); log.append(f"{name}: ok")
            except Exception:
                log.append(f"{name}: FAILED\n" + traceback.format_exc())
    (ROOT / "data/fetch_log.txt").write_text("\n".join(log) + "\n")
    print("\n".join(log))
