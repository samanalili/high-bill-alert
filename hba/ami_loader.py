import pandas as pd

REQUIRED_COLUMNS = ["account_id", "date", "kwh", "temp_f"]


# loads real meter reads (one row per account per day) and makes sure the columns are there.
# whatever comes out of here can go straight into alert.evaluate()
def load_ami_csv(path):
    df = pd.read_csv(path, parse_dates=["date"])
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"AMI file is missing columns: {missing}")
    return df[REQUIRED_COLUMNS].sort_values(["account_id", "date"]).reset_index(drop=True)


# splits the meter reads into one table per account, since alert.evaluate() wants one at a time
def split_by_account(df):
    return {acct: g.reset_index(drop=True) for acct, g in df.groupby("account_id")}
