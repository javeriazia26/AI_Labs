import zipfile
import pandas as pd

ZIP_PATH = r"D:\Jirzo\rba-dataset.zip"   # change to where your file is
CHUNK = 1_000_000

with zipfile.ZipFile(ZIP_PATH) as z:
    csv_name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    print("File inside zip:", csv_name)

    with z.open(csv_name) as f:
        header = pd.read_csv(f, nrows=0)
    print("Columns:", list(header.columns))

    total = failed = attack_ip = ato = both = 0
    ato_users = set()

    with z.open(csv_name) as f:
        for chunk in pd.read_csv(
            f,
            usecols=["User ID", "Login Successful", "Is Attack IP", "Is Account Takeover"],
            chunksize=CHUNK,
        ):
            ok = chunk["Login Successful"].astype(str).str.lower().eq("true")
            aip = chunk["Is Attack IP"].astype(str).str.lower().eq("true")
            at = chunk["Is Account Takeover"].astype(str).str.lower().eq("true")

            total += len(chunk)
            failed += int((~ok).sum())
            attack_ip += int(aip.sum())
            ato += int(at.sum())
            both += int((aip & at).sum())
            ato_users.update(chunk.loc[at, "User ID"].tolist())
            print(f"...{total:,} rows read", end="\r")

print("\n")
print(f"Total rows:                {total:,}")
print(f"Failed logins:             {failed:,}")
print(f"Is Attack IP = true:       {attack_ip:,}")
print(f"Is Account Takeover = true:{ato:,}")
print(f"Takeover AND attack IP:    {both:,}")
print(f"Users with a takeover:     {len(ato_users):,}")