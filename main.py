from datetime import datetime, timedelta
from engine.build_vault import build_data_vault
from engine.export_snapshots import export_snapshots
import os

if os.path.exists("data/dwh.sqlite"):
    os.remove("data/dwh.sqlite")

def main():
    base_time = datetime(2025, 10, 24, 12, 0, 0)  # startmoment voor dag 1
    for day in [1, 2, 3]:
        snapshot_time = base_time + timedelta(days=day - 1)
        print(f"=== Processing Day {day} (as of {snapshot_time}) ===")
        build_data_vault(f"data/source/day{day}", snapshot_time)  # <-- hier load_time toegevoegd
        export_snapshots(snapshot_label=f"day{day}", snapshot_time=snapshot_time)
    print("=== All daily loads completed ===")

if __name__ == "__main__":
    main()
