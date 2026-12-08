import os

# just the facts: how much higher, what the bill looks like, and tier 2 if it applies.
# the cause (weather vs home) stays internal, it's shown in the app but not sent
def customer_message(r):
    pct = r["pct_change"] * 100
    msg = (f"Your electricity use this billing period is running about {pct:.0f}% higher "
           f"than the same period last year. At this pace your bill will be around "
           f"${r['projected_bill']:.0f}, compared to ${r['last_year_bill']:.0f} last year.")

    if r["crosses_tier2"]:
        msg += (" You're on track to use over 1,000 kWh, and usage above that is billed "
                "at the higher Tier 2 rate.")
    return msg


# same tips go in every alert for now. could pick by cause once the job has weather
SMS_TIP = "Tip: Set your thermostat 3-5F higher to save."
TIPS = [
    ("Raise your thermostat a few degrees",
     "Cooling is a big part of summer use. Try 78F when you're home and higher when you're away."),
    ("Run big appliances after 8pm",
     "Dishwashers, washers and dryers use less of your peak-hour power later in the evening."),
    ("Check your AC filter",
     "A dirty filter makes your AC work harder. Clean or replace it every month in summer."),
]


# short text message, has to fit in one SMS (160 characters)
# budget billing customers get a % instead of $, since their payment doesn't change right away
def sms_message(r, budget_billing=False):
    if budget_billing:
        return (f"LADWP: Your use is on pace to be {r['pct_change'] * 100:.0f}% higher than "
                f"last year, which could raise your Budget Billing payment. " + SMS_TIP)
    more = r["projected_bill"] - r["last_year_bill"]
    return (f"LADWP: Your bill is on pace for about ${r['projected_bill']:.0f}, ${more:.0f} "
            f"more than this time last year. " + SMS_TIP)


# email layout lives in an html file, this just fills in the blanks
TEMPLATE = os.path.join(os.path.dirname(__file__), "templates", "alert_email.html")

BLUE = "#2a78d6"
GRAY = "#9a9993"


# one bar in the "this period vs last year" comparison. width is % of the bigger one
def bar(label, value_text, width, color):
    return (f"<div style='font-size:13px;color:#52514e;margin:10px 0 4px'>{label}"
            f"<span style='float:right;font-weight:bold;color:#222'>{value_text}</span></div>"
            f"<div style='background:{color};height:14px;border-radius:7px;width:{width:.0f}%'></div>")


# full html email. r is the projection from run_alerts.project(), row is the billing row
def email_html(r, row, budget_billing=False):
    start, end = row["cycle_start"], row["cycle_end"]
    pct = r["pct_change"] * 100

    # budget billing: talk in kWh and %, their payment is flat so $ would be misleading
    if budget_billing:
        headline = f"Your use is projected to be {r['projected_kwh']:,.0f} kWh"
        compare = f"That's {pct:.0f}% more than the same time last year."
        this_val, last_val = r["projected_kwh"], r["last_year_kwh"]
        fmt = lambda v: f"{v:,.0f} kWh"
    else:
        headline = f"Your bill is projected to be ${r['projected_bill']:,.2f}"
        compare = (f"That's ${r['projected_bill'] - r['last_year_bill']:,.2f} more than "
                   f"the same time last year.")
        this_val, last_val = r["projected_bill"], r["last_year_bill"]
        fmt = lambda v: f"${v:,.0f}"

    biggest = max(this_val, last_val)
    bars = (bar("Same period last year", fmt(last_val), last_val / biggest * 100, GRAY)
            + bar("This period, projected", fmt(this_val), this_val / biggest * 100, BLUE))

    # extra boxes that only show up when they apply
    budget_note = ""
    if budget_billing:
        budget_note = ("<p style='background:#fff6e5;border-radius:8px;padding:12px 16px;"
                       "font-size:14px;margin:20px 0 0'><b>You're on Budget Billing.</b> "
                       "Your monthly payment stays the same for now, but it's based on what "
                       "you use. Using more now can raise your payment when it's recalculated.</p>")
    tier_note = ""
    if r["crosses_tier2"]:
        tier_note = ("<p style='font-size:14px;color:#52514e;margin:16px 0 0'>You're on track "
                     "to use over 1,000 kWh. Use above that is billed at the higher Tier 2 rate.</p>")

    tips = "".join(
        f"<p style='margin:0 0 16px'><b style='color:{BLUE}'>{title}</b><br>"
        f"<span style='font-size:14px;color:#52514e'>{text}</span></p>"
        for title, text in TIPS)

    with open(TEMPLATE) as f:
        page = f.read()
    return page.format(
        account_last4=str(row["account_id"])[-4:],
        headline=headline,
        compare=compare,
        bars=bars,
        budget_note=budget_note,
        tier_note=tier_note,
        period=f"{start:%b %-d} – {end:%b %-d, %Y}",
        through=f"{r['run_date']:%b %-d}",
        tips=tips,
    )
