"""Compute independent reference metrics from the bundled Extended JSON data.

This script is intentionally separate from the notebook's MongoDB aggregation
pipelines.  It provides a lightweight way to cross-check the reported answers.
"""

from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from bson.json_util import loads


DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "sales.json"


def main() -> None:
    with DATA_PATH.open(encoding="utf-8") as source:
        documents = [loads(line) for line in source if line.strip()]

    locations = Counter(document["storeLocation"] for document in documents)
    methods = Counter(document["purchaseMethod"] for document in documents)
    coupons = Counter(document["couponUsed"] for document in documents)
    years = Counter(document["saleDate"].year for document in documents)
    months = Counter(document["saleDate"].month for document in documents)

    quantities: Counter[str] = Counter()
    product_revenue: defaultdict[str, Decimal] = defaultdict(Decimal)
    store_revenue: defaultdict[str, Decimal] = defaultdict(Decimal)
    method_revenue: defaultdict[str, Decimal] = defaultdict(Decimal)
    coupon_product_revenue: defaultdict[str, Decimal] = defaultdict(Decimal)
    prices: defaultdict[str, list[Decimal]] = defaultdict(list)
    store_transaction_values: defaultdict[str, list[Decimal]] = defaultdict(list)
    transaction_values: list[Decimal] = []

    for document in documents:
        transaction_total = Decimal("0")
        for item in document["items"]:
            price = item["price"].to_decimal()
            quantity = item["quantity"]
            line_revenue = price * quantity
            quantities[item["name"]] += quantity
            product_revenue[item["name"]] += line_revenue
            prices[item["name"]].append(price)
            transaction_total += line_revenue
            if document["couponUsed"]:
                coupon_product_revenue[item["name"]] += line_revenue

        store_revenue[document["storeLocation"]] += transaction_total
        method_revenue[document["purchaseMethod"]] += transaction_total
        store_transaction_values[document["storeLocation"]].append(transaction_total)
        transaction_values.append(transaction_total)

    print("Documents:", len(documents))
    print("Locations:", locations.most_common())
    print("Purchase methods:", methods.most_common())
    print("Coupon usage:", coupons)
    print("Years:", sorted(years.items()))
    print("Months:", sorted(months.items()))
    print("Products:", sorted(quantities), len(quantities))
    print(
        "Average satisfaction:",
        sum(document["customer"]["satisfaction"] for document in documents)
        / len(documents),
    )
    print("Quantity sold:", quantities.most_common())
    print(
        "Product revenue:",
        sorted(product_revenue.items(), key=lambda item: item[1], reverse=True),
    )
    print(
        "Store revenue:",
        sorted(store_revenue.items(), key=lambda item: item[1], reverse=True),
    )
    print(
        "Purchase-method revenue:",
        sorted(method_revenue.items(), key=lambda item: item[1], reverse=True),
    )
    print(
        "Average transaction value by store:",
        sorted(
            (
                (store, sum(values) / len(values))
                for store, values in store_transaction_values.items()
            ),
            key=lambda item: item[1],
            reverse=True,
        ),
    )
    print(
        "Coupon product revenue:",
        sorted(coupon_product_revenue.items(), key=lambda item: item[1], reverse=True),
    )
    print(
        "Average selling price:",
        sorted(
            (
                (product, sum(values) / len(values))
                for product, values in prices.items()
            ),
            key=lambda item: item[1],
            reverse=True,
        ),
    )
    print(
        "Transaction values:",
        {
            "total": sum(transaction_values),
            "average": sum(transaction_values) / len(transaction_values),
            "minimum": min(transaction_values),
            "median": sorted(transaction_values)[len(transaction_values) // 2],
            "maximum": max(transaction_values),
        },
    )

    threshold = Decimal("1000")
    classes = Counter(
        "High Value" if value >= threshold else "Low Value"
        for value in transaction_values
    )
    print("Value classes ($1,000 threshold):", classes)

    boundaries = [
        Decimal("0"),
        Decimal("500"),
        Decimal("1000"),
        Decimal("2000"),
        Decimal("5000"),
        Decimal("10000"),
        Decimal("20000"),
    ]
    buckets: Counter[str] = Counter()
    for value in transaction_values:
        for lower, upper in zip(boundaries, boundaries[1:]):
            if lower <= value < upper:
                buckets[f"${lower:,.0f}-${upper:,.0f}"] += 1
                break
        else:
            buckets["$20,000+"] += 1
    print("Value ranges:", buckets)


if __name__ == "__main__":
    main()

