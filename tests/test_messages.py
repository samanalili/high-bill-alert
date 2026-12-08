import pandas as pd

from hba.messages import email_html, sms_message

# a made up projection, same keys run_alerts.project() returns
R = {
    "run_date": pd.Timestamp("2026-08-31"),
    "projected_kwh": 1674.0,
    "last_year_kwh": 1250.0,
    "projected_bill": 547.05,
    "last_year_bill": 391.60,
    "pct_change": 0.339,
    "bill_diff": 155.45,
    "crosses_tier2": True,
}
ROW = {"account_id": "A1001", "cycle_start": pd.Timestamp("2026-08-01"),
       "cycle_end": pd.Timestamp("2026-09-30")}


# both versions of the text fit in one SMS
def test_sms_fits_in_one_text():
    assert len(sms_message(R)) <= 160
    assert len(sms_message(R, budget_billing=True)) <= 160


# regular text has the projected bill and how much more it is
def test_sms_gives_dollars_normally():
    msg = sms_message(R)
    assert "$547" in msg and "$155 more" in msg


# budget billing text uses % and mentions budget billing, no $
def test_budget_billing_sms_has_no_dollars():
    msg = sms_message(R, budget_billing=True)
    assert "$" not in msg
    assert "34%" in msg and "Budget Billing" in msg


# regular email has the bill, the comparison, and the masked account
def test_email_shows_bill_and_comparison():
    page = email_html(R, ROW)
    assert "projected to be $547.05" in page
    assert "$155.45 more than the same time last year" in page
    assert "Budget Billing" not in page
    assert "****1001" in page


# budget billing email uses kWh and % and has the budget billing note
def test_budget_billing_email_talks_usage():
    page = email_html(R, ROW, budget_billing=True)
    assert "1,674 kWh" in page
    assert "34% more than the same time last year" in page
    assert "on Budget Billing" in page
    assert "projected to be $" not in page
