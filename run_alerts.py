# nightly high bill alert job (MVP)
# run it like: python run_alerts.py 2026-08-31
#
# every night, check everyone who's halfway through their billing cycle, guess
# their bill, and if it's way higher than the same cycle last year, queue an alert.
# nothing actually gets sent yet, alerts just go into a csv for the CRM
#
# example alert:
#   Your electricity use this billing period is running about 34% higher than the
#   same period last year. At this pace your bill will be around $547, compared to
#   $392 last year. You're on track to use over 1,000 kWh, and usage above that is
#   billed at the higher Tier 2 rate.

import math
import os
import sys

import pandas as pd

# price_bill() turns kWh into dollars (same as the POC). sms_message() and email_html()
# write the alert for each channel
from hba import config
from hba.messages import email_html, sms_message
from hba.pricing import price_bill

# rates (R-1A, off the 9/30/2026 bill). first 1000 kWh is tier 1, the rest is tier 2
TIER_CUTOFF_KWH = 1000
TIER1_PRICE = 0.264  # $/kWh
TIER2_PRICE = 0.323     # $/kWh

# alert rules, both have to be true
PCT_THRESHOLD = 0.15  # usage up more than 15%
DOLLAR_THRESHOLD = 5.0 # bill up more than $5 so small bills don't alert over pennies
MIN_YEARS_HISTORY = 2  # newer customers don't have a fair last year to compare to

# inputs are fake stand-ins for MDMS + billing
DATA = "data"
USAGE_FILE = os.path.join(DATA, "mdms_daily_usage.csv")  # daily kWh per account
BILLING_FILE = os.path.join(DATA, "billing.csv")      # one row per account
SENT_FILE = os.path.join(DATA, "sent_alerts.csv")    # who already got alerted
OUT_FILE = os.path.join(DATA, "alerts_out.csv")           # the "CRM inbox"
EMAIL_DIR = os.path.join(DATA, "emails")        # one html file per email alert

# price_bill() reads rates from hba/config, so copy ours over or changing them up top does nothing
config.TIER1_LIMIT_KWH = TIER_CUTOFF_KWH
config.TIER1_RATE = TIER1_PRICE
config.TIER2_RATE = TIER2_PRICE


# step 1: load everything
def load_data():
    usage = pd.read_csv(USAGE_FILE, parse_dates=["date"])
    billing = pd.read_csv(BILLING_FILE, parse_dates=["cycle_start", "cycle_end"])

    # no sent log until the first alert goes out, so start empty
    if os.path.exists(SENT_FILE):
        sent = pd.read_csv(SENT_FILE, parse_dates=["cycle_start"])
    else:
        sent = pd.DataFrame(columns=["account_id", "cycle_start", "sent_on"])
    return usage, billing, sent


# how long a cycle is. +1 since both ends count (aug 1 to sep 30 is 61 days)
def cycle_days(row):
    return (row["cycle_end"] - row["cycle_start"]).days + 1


# step 2: is tonight this account's halfway day?
# day 1 = cycle start. halfway = days / 2 rounded up, so day 31 of 61 (same as POC)
def is_halfway(row, run_date):
    day = (run_date - row["cycle_start"]).days + 1
    return day == math.ceil(cycle_days(row) / 2)


# step 3: who we don't alert. returns the reason, or None if they're fine
def skip_reason(row):
    if row["customer_type"] != "residential":
        return "not residential"
    if row["years_of_history"] < MIN_YEARS_HISTORY:
        return "under 2 years of history"
    if row["opted_out"]:
        return "opted out"
    return None


# steps 4 + 5: guess the bill and compare to last year
def project(row, usage, run_date):
    # this account's usage from cycle start up to tonight
    mine = usage[(usage["account_id"] == row["account_id"])
                 & (usage["date"] >= row["cycle_start"])
                 & (usage["date"] <= run_date)]

    # avg kWh/day so far x days in the cycle = where they end up at this pace
    projected_kwh = mine["kwh"].mean() * cycle_days(row)
    projected_bill = price_bill(projected_kwh)

    # the message functions read these keys
    r = {
        "run_date": run_date,
        "projected_kwh": projected_kwh,
        "last_year_kwh": row["last_year_kwh"],
        "projected_bill": projected_bill,
        "last_year_bill": row["last_year_bill"],
        "pct_change": projected_kwh / row["last_year_kwh"] - 1,   # 0.34 = up 34%
        "bill_diff": projected_bill - row["last_year_bill"],
        "crosses_tier2": projected_kwh > TIER_CUTOFF_KWH,         # adds a tier 2 warning
    }
    # the actual decision: both rules have to pass
    r["alert"] = r["pct_change"] > PCT_THRESHOLD and r["bill_diff"] > DOLLAR_THRESHOLD
    return r


# budget billing customers pay a flat amount each month, so their alert talks usage not $
# older billing exports might not have the column, so missing = not on budget billing
def on_budget_billing(row):
    return bool(row.get("budget_billing", False))


# step 6: one alert per cycle, so check the sent log for this account + cycle
def already_sent(sent, row):
    hits = sent[(sent["account_id"] == row["account_id"])
                & (sent["cycle_start"] == row["cycle_start"])]
    return len(hits) > 0


# step 7: "send" to CRM. really just adding rows to a csv
# header only goes in if the file is new, otherwise it'd repeat every run
def append_csv(rows, path):
    pd.DataFrame(rows).to_csv(path, mode="a", header=not os.path.exists(path), index=False)


# the main job, runs all the steps in order
def run_nightly(run_date):
    run_date = pd.Timestamp(run_date)
    usage, billing, sent = load_data()

    # only accounts at their halfway day tonight
    due = billing[billing.apply(is_halfway, axis=1, run_date=run_date)]

    results = []      # one row per account checked, the app shows these too
    alerts = []       # goes to alerts_out.csv (the CRM)
    sent_rows = []    # goes to sent_alerts.csv so they don't get alerted twice

    # each check either records a result and moves on, or lets the account through
    for _, row in due.iterrows():
        acct = row["account_id"]

        reason = skip_reason(row)
        if reason:
            results.append({"account_id": acct, "result": "skipped", "detail": reason})
            continue

        r = project(row, usage, run_date)
        pct = f"usage {r['pct_change'] * 100:+.1f}%"
        if not r["alert"]:
            results.append({"account_id": acct, "result": "no alert", "detail": pct})
            continue

        if already_sent(sent, row):
            results.append({"account_id": acct, "result": "already alerted",
                            "detail": f"{pct}, already alerted this cycle"})
            continue

        # made it through everything, build the alert
        budget = on_budget_billing(row)
        channel = row["contact_pref"]          # text, email, etc

        # email gets the full html version saved to a file, everyone else gets the short text
        email_file = ""
        if channel == "email":
            os.makedirs(EMAIL_DIR, exist_ok=True)
            email_file = os.path.join(EMAIL_DIR, f"{acct}_{run_date.date()}.html")
            with open(email_file, "w") as f:
                f.write(email_html(r, row, budget))

        alert = {
            "run_date": run_date.date(),
            "account_id": acct,
            "channel": channel,
            "budget_billing": budget,
            "projected_bill": round(r["projected_bill"], 2),
            "last_year_bill": round(r["last_year_bill"], 2),
            "pct_change": round(r["pct_change"] * 100, 1),
            "message": sms_message(r, budget),
            "email_file": email_file,
        }
        alerts.append(alert)
        sent_rows.append({"account_id": acct, "cycle_start": row["cycle_start"].date(),
                          "sent_on": run_date.date()})
        results.append({"account_id": acct, "result": "alerted",
                        "detail": f"{pct}, ${alert['projected_bill']:.0f} vs "
                                  f"${alert['last_year_bill']:.0f}, via {alert['channel']}",
                        "channel": channel, "message": alert["message"],
                        "email_file": email_file})

    if alerts:
        append_csv(alerts, OUT_FILE)
        append_csv(sent_rows, SENT_FILE)

    print_summary(run_date, results)
    return results


# quick printout of what happened, grouped by result
def print_summary(run_date, results):
    print(f"run date {run_date.date()}: {len(results)} accounts at their halfway day")
    for kind in ["skipped", "no alert", "already alerted", "alerted"]:
        rows = [x for x in results if x["result"] == kind]
        # "already alerted" only shows up when it happens
        if kind == "already alerted" and not rows:
            continue
        print(f"  {kind}: {len(rows)}")
        for x in rows:
            print(f"    {x['account_id']}  {x['detail']}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python run_alerts.py YYYY-MM-DD")
        sys.exit(1)
    run_nightly(sys.argv[1])
