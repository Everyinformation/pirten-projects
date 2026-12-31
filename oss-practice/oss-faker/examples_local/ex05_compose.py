import csv
import io
import json
from datetime import datetime, timezone
from decimal import Decimal
from statistics import mean

from faker import Faker


def build_event_csv(count: int = 3) -> str:
    fake = Faker("en_US")
    fake.seed_instance(2025)
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    end = datetime(2024, 1, 31, tzinfo=timezone.utc)

    rows = []
    for _ in range(count):
        amount = fake.pydecimal(left_digits=2, right_digits=2, positive=True)
        rows.append(
            {
                "id": fake.unique.uuid4(),
                "email": fake.safe_email(),
                "amount": format(amount, ".2f"),
                "occurred_at": fake.date_time_between(start, end, tzinfo=timezone.utc).isoformat(),
            }
        )

    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def main() -> None:
    csv_text = build_event_csv()
    records = list(csv.DictReader(io.StringIO(csv_text)))
    average_amount = mean(Decimal(record["amount"]) for record in records)
    summary = {
        "row_count": len(records),
        "average_amount": f"{average_amount:.2f}",
        "first_event_year": datetime.fromisoformat(records[0]["occurred_at"]).year,
    }

    print("csv:")
    print(csv_text, end="")
    print("summary:")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
