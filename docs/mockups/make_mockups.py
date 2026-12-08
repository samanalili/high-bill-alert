# builds static mockups of the alert (email + text) for slides/docs
# run from the project folder: python docs/mockups/make_mockups.py
# then screenshot the html files, or open them in a browser

import html
import os
import sys

import pandas as pd

sys.path.insert(0, os.getcwd())
from hba.messages import email_html, sms_message

OUT = os.path.join("docs", "mockups")

# example numbers, same as A1007 in the sample data
R = {
    "run_date": pd.Timestamp("2026-08-31"),
    "projected_kwh": 1680.0,
    "last_year_kwh": 1150.2,
    "projected_bill": 549.36,
    "last_year_bill": 355.02,
    "pct_change": 0.46,
    "crosses_tier2": True,
}
ROW = {"account_id": "A1007", "cycle_start": pd.Timestamp("2026-08-01"),
       "cycle_end": pd.Timestamp("2026-09-30")}


# a phone with the text in it, like the oracle sms screenshots
def phone(text):
    return f"""
<div style="width:300px;height:600px;border:10px solid #222;border-radius:40px;background:#fff;
            font-family:Helvetica,Arial,sans-serif;overflow:hidden">
  <div style="background:#f6f6f6;border-bottom:1px solid #ddd;padding:28px 0 10px;text-align:center">
    <div style="width:36px;height:36px;border-radius:50%;background:#2a78d6;color:#fff;margin:0 auto 4px;
                line-height:36px;font-size:13px;font-weight:bold">DWP</div>
    <div style="font-size:12px">LADWP</div>
  </div>
  <div style="padding:16px 12px">
    <div style="font-size:11px;color:#999;text-align:center;margin-bottom:8px">Mon, Aug 31 6:02 PM</div>
    <div style="background:#e9e9eb;border-radius:18px;padding:10px 14px;font-size:14px;line-height:1.35;
                max-width:230px">{html.escape(text)}</div>
  </div>
</div>"""


# email on the left, phone on the right
# height is how tall the email is, so there's no empty space under it
def page(title, email, text, height):
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{title}</title></head>
<body style="margin:0;padding:40px;background:#e4e4e0;font-family:Helvetica,Arial,sans-serif">
  <div style="font-size:22px;font-weight:bold;margin-bottom:24px">{title}</div>
  <div style="display:flex;gap:48px;align-items:flex-start">
    <div>
      <div style="font-size:14px;color:#52514e;margin-bottom:8px">Email · Subject: Unusual electric usage</div>
      <iframe srcdoc="{html.escape(email)}" style="width:600px;height:{height}px;border:0;
              box-shadow:0 2px 12px rgba(0,0,0,.15)"></iframe>
    </div>
    <div>
      <div style="font-size:14px;color:#52514e;margin-bottom:8px">Text · {len(text)} characters</div>
      {phone(text)}
    </div>
  </div>
</body></html>"""


for name, title, budget, height in [("regular", "High Bill Alert", False, 850),
                                    ("budget_billing", "High Bill Alert: Budget Billing customer", True, 942)]:
    path = os.path.join(OUT, f"{name}.html")
    with open(path, "w") as f:
        f.write(page(title, email_html(R, ROW, budget), sms_message(R, budget), height))
    print("wrote", path)
