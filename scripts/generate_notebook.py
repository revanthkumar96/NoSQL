"""Generate the completed MongoDB business case-study notebook."""

from pathlib import Path
from textwrap import dedent

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "notebooks" / "MongoDB_Business_Case_Study_Completed.ipynb"


def markdown(source: str):
    return nbf.v4.new_markdown_cell(dedent(source).strip())


def code(source: str):
    return nbf.v4.new_code_cell(dedent(source).strip())


def question(number: int, title: str, objective: str):
    return [
        markdown(f"# Question {number}: {title}"),
        markdown(f"""
        ## Business Objective

        {objective}
        """),
    ]


def main() -> None:
    notebook = nbf.v4.new_notebook()
    notebook.metadata = {
        "kernelspec": {
            "display_name": "Python 3 (ipykernel)",
            "language": "python",
            "name": "python3",
        },
        "language_info": {"name": "python", "version": "3.11"},
    }

    cells = [
        markdown("""
        # MongoDB Exploratory Data Analysis (EDA) Business Case Study

        ---

        ## Student Information

        | Particular | Details |
        |---|---|
        | Student Name | S. Revanth Kumar |
        | Roll Number | **Add roll number before submission** |
        | Branch | CSE-AI |
        | Year & Semester | IV Year & I Semester |
        | Subject | NoSQL Databases |
        | Case Study Title | Exploratory Data Analysis using MongoDB |
        | Faculty Name | Mr B A V L Sainadh |
        | Date | 01 August 2026 |

        ---
        """),
        markdown("""
        # Executive Summary

        This case study analyzes **5,000 retail sales transactions** from
        MongoDB's `sample_supplies.sales` dataset. Standard PyMongo operations
        and aggregation pipelines are used to answer all 20 assigned business
        questions, progressing from descriptive counts to revenue analysis,
        customer-value segmentation, `$facet` reporting, and an executive
        dashboard.

        The analysis finds that laptops dominate revenue, Denver leads both
        transaction volume and total revenue, Austin has the highest average
        transaction value, and in-store purchasing remains the largest sales
        channel. The final section converts these findings into practical
        inventory, channel, promotion, and store-management recommendations.
        """),
        markdown("""
        # Dataset Information

        | Attribute | Details |
        |---|---|
        | Dataset | `sample_supplies` |
        | Database | `sample_supplies` |
        | Collection | `sales` |
        | Business domain | Retail sales |
        | Source | MongoDB sample dataset |
        | Unit of analysis | One sales transaction per document |

        Each document contains the sale date, store location, purchase method,
        coupon flag, an embedded customer document, and an array of purchased
        item documents. This combination of embedded documents and arrays makes
        it well suited to MongoDB's document model.
        """),
        markdown("""
        # Business Objectives

        - Measure transaction activity, revenue, and customer satisfaction.
        - Compare stores, purchase channels, products, and time periods.
        - examine arrays and embedded documents with MongoDB aggregation.
        - Build reusable business summaries with `$facet`.
        - Translate analytical findings into actionable recommendations.
        """),
        markdown("""
        # Environment Setup

        The next cell imports the required packages, configures charts, and
        defines small helpers for displaying MongoDB numeric values. The
        notebook prefers a real MongoDB server at `mongodb://localhost:27017`.
        If one is unavailable, it uses `mongomock` and the bundled dataset so
        that every result remains reproducible.
        """),
        code("""
        %matplotlib inline

        import json
        import os
        from datetime import datetime, timezone
        from pathlib import Path
        from pprint import pprint

        import matplotlib.pyplot as plt
        import mongomock
        import numpy as np
        import pandas as pd
        import seaborn as sns
        from bson import ObjectId
        from bson.decimal128 import Decimal128
        from IPython.display import display
        from pymongo import MongoClient
        from pymongo.errors import PyMongoError

        pd.set_option("display.max_columns", None)
        pd.set_option("display.width", 140)
        pd.set_option("display.float_format", lambda value: f"{value:,.2f}")
        sns.set_theme(style="whitegrid", context="notebook")
        plt.rcParams.update({"figure.figsize": (10, 5.5), "figure.dpi": 110})

        COLORS = ["#2563EB", "#14B8A6", "#F59E0B", "#EF4444", "#8B5CF6", "#64748B", "#EC4899"]


        def as_number(value):
            # Convert BSON Decimal128 values for Pandas and Matplotlib.
            if isinstance(value, Decimal128):
                return float(value.to_decimal())
            return value


        def results_frame(results, rename=None):
            frame = pd.DataFrame(results)
            if rename:
                frame = frame.rename(columns=rename)
            for column in frame.columns:
                frame[column] = frame[column].map(as_number)
            return frame


        def currency_axis(axis, axis_name="y"):
            formatter = plt.FuncFormatter(lambda value, _: f"${value / 1_000_000:.1f}M" if abs(value) >= 1_000_000 else f"${value / 1_000:.0f}K")
            getattr(axis, f"{axis_name}axis").set_major_formatter(formatter)
        """),
        markdown("""
        ## Connect and Load the Dataset

        MongoDB's Extended JSON values are converted only for the in-memory
        fallback. A real MongoDB import retains the source `Decimal128`, date,
        integer, and `ObjectId` types. Existing collections are never
        overwritten; the included 5,000 documents are loaded only when the
        collection is empty.
        """),
        code("""
        def convert_extended_json(value):
            if isinstance(value, list):
                return [convert_extended_json(item) for item in value]
            if not isinstance(value, dict):
                return value
            if "$oid" in value:
                return ObjectId(value["$oid"])
            if "$numberDecimal" in value:
                # mongomock performs arithmetic reliably with regular numbers.
                return float(value["$numberDecimal"])
            if "$numberInt" in value or "$numberLong" in value:
                return int(value.get("$numberInt", value.get("$numberLong")))
            if "$date" in value:
                milliseconds = convert_extended_json(value["$date"])
                return datetime.fromtimestamp(milliseconds / 1000, tz=timezone.utc).replace(tzinfo=None)
            return {key: convert_extended_json(item) for key, item in value.items()}


        candidates = [Path.cwd(), *Path.cwd().parents]
        REPOSITORY_ROOT = next(
            (candidate for candidate in candidates if (candidate / "data" / "sales.json").exists()),
            None,
        )
        if REPOSITORY_ROOT is None:
            raise FileNotFoundError("Run this notebook from inside the repository so data/sales.json can be found.")

        mongo_uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
        try:
            client = MongoClient(mongo_uri, serverSelectionTimeoutMS=1500, connectTimeoutMS=1500)
            client.admin.command("ping")
            backend = f"MongoDB ({mongo_uri})"
        except PyMongoError:
            client = mongomock.MongoClient()
            backend = "mongomock (reproducible in-memory fallback)"

        db = client["sample_supplies"]
        sales = db["sales"]

        if sales.count_documents({}) == 0:
            batch = []
            with (REPOSITORY_ROOT / "data" / "sales.json").open(encoding="utf-8") as source:
                for line in source:
                    if line.strip():
                        batch.append(convert_extended_json(json.loads(line)))
                    if len(batch) == 500:
                        sales.insert_many(batch)
                        batch.clear()
            if batch:
                sales.insert_many(batch)

        print(f"Backend    : {backend}")
        print(f"Database   : {db.name}")
        print(f"Collection : {sales.name}")
        print(f"Documents  : {sales.count_documents({}):,}")
        """),
        markdown("""
        # Understanding and Validating the Dataset

        Before answering business questions, inspect one transaction and check
        the analytical fields for missing values. Customer email is excluded
        from the preview because it is not needed for this study.
        """),
        code("""
        sample_document = sales.find_one({}, {"customer.email": 0})
        pprint(sample_document)

        required_fields = [
            "saleDate", "items", "storeLocation", "customer.satisfaction",
            "couponUsed", "purchaseMethod",
        ]
        quality_rows = [
            {
                "Field": field,
                "Missing Documents": sales.count_documents({field: {"$exists": False}}),
                "Missing %": 100 * sales.count_documents({field: {"$exists": False}}) / sales.count_documents({}),
            }
            for field in required_fields
        ]
        quality_df = pd.DataFrame(quality_rows)
        display(quality_df)
        """),
        markdown("""
        **Validation result.** The collection contains the expected nested
        structure, and all fields required by the 20 analyses are present.
        Prices and quantities are analyzed at the item-array level; customer
        satisfaction is analyzed at the transaction-document level.
        """),
        markdown("""
        # Exploratory Data Analysis

        Each answer contains a business objective, MongoDB/PyMongo query,
        visualization, and interpretation. Revenue is defined as
        `item price × item quantity`; a transaction's value is the sum of its
        item-line revenue.
        """),
    ]

    cells += question(
        1,
        "What is the total number of sales transactions recorded in the dataset?",
        "Establish the overall level of recorded business activity and a baseline KPI for the remaining analyses.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        total_transactions = sales.count_documents({})
        print(f"Total Sales Transactions: {total_transactions:,}")
        """),
        markdown("## Code for Visualization"),
        code("""
        fig, ax = plt.subplots(figsize=(8, 2.8))
        ax.axis("off")
        ax.text(0.5, 0.62, f"{total_transactions:,}", ha="center", va="center", fontsize=36, weight="bold", color=COLORS[0])
        ax.text(0.5, 0.25, "Recorded sales transactions", ha="center", va="center", fontsize=14, color="#475569")
        plt.show()
        """),
        markdown("""
        ## Business Insight

        The dataset contains **5,000 transactions**. This is the observation
        base for every subsequent percentage and comparison. It measures
        activity volume, not financial performance; revenue and basket value
        are analyzed separately below.
        """),
    ]

    cells += question(
        2,
        "How many sales transactions were processed by each store location, and how do the transaction volumes compare?",
        "Identify high- and low-activity stores to support staffing, inventory, and operational planning.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        store_count_pipeline = [
            {"$group": {"_id": "$storeLocation", "Total Transactions": {"$sum": 1}}},
            {"$sort": {"Total Transactions": -1, "_id": 1}},
        ]
        store_count_df = results_frame(
            sales.aggregate(store_count_pipeline), {"_id": "Store Location"}
        )
        store_count_df["Share (%)"] = 100 * store_count_df["Total Transactions"] / total_transactions
        display(store_count_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        ax = sns.barplot(data=store_count_df, x="Total Transactions", y="Store Location", hue="Store Location", palette="Blues_r", legend=False)
        ax.set(title="Transaction Volume by Store", xlabel="Transactions", ylabel="")
        for container in ax.containers:
            ax.bar_label(container, fmt="{:,.0f}", padding=4)
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        **Denver leads with 1,549 transactions (31.0%)**, followed by Seattle
        with 1,134. San Diego records the fewest (346). High-volume locations
        need proportionally stronger staffing and replenishment, while the
        lowest-volume store warrants local demand and conversion analysis.
        Transaction count alone should not be treated as profit or revenue.
        """),
    ]

    cells += question(
        3,
        "How many sales transactions were completed using each purchase method, and how do customer preferences compare?",
        "Measure channel preference across in-store, online, and phone purchasing to guide channel investment.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        method_count_pipeline = [
            {"$group": {"_id": "$purchaseMethod", "Total Transactions": {"$sum": 1}}},
            {"$sort": {"Total Transactions": -1}},
        ]
        method_count_df = results_frame(
            sales.aggregate(method_count_pipeline), {"_id": "Purchase Method"}
        )
        method_count_df["Share (%)"] = 100 * method_count_df["Total Transactions"] / total_transactions
        display(method_count_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        ax = sns.barplot(data=method_count_df, x="Purchase Method", y="Total Transactions", hue="Purchase Method", palette=COLORS[:3], legend=False)
        ax.set(title="Transactions by Purchase Method", xlabel="", ylabel="Transactions")
        for container in ax.containers:
            ax.bar_label(container, fmt="{:,.0f}", padding=3)
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        **In-store is the dominant channel with 2,819 transactions (56.4%)**;
        online contributes 1,585 (31.7%) and phone 596 (11.9%). The physical
        channel remains central, but almost one-third of purchases are online,
        justifying continued digital investment. Phone is a smaller, potentially
        service-intensive channel whose cost-to-serve should be monitored.
        """),
    ]

    cells += question(
        4,
        "How many sales transactions were completed using coupons, and how many were completed without coupons?",
        "Measure coupon adoption as a first indicator of promotional campaign reach.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        coupon_pipeline = [
            {"$group": {"_id": "$couponUsed", "Total Transactions": {"$sum": 1}}},
            {"$sort": {"_id": -1}},
        ]
        coupon_df = results_frame(sales.aggregate(coupon_pipeline), {"_id": "Coupon Used"})
        coupon_df["Coupon Used"] = coupon_df["Coupon Used"].map({True: "Used", False: "Not used"})
        coupon_df["Share (%)"] = 100 * coupon_df["Total Transactions"] / total_transactions
        display(coupon_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        fig, ax = plt.subplots(figsize=(7, 5))
        ax.pie(coupon_df["Total Transactions"], labels=coupon_df["Coupon Used"], autopct="%1.1f%%", startangle=90, colors=[COLORS[2], "#CBD5E1"], wedgeprops={"width": 0.45, "edgecolor": "white"})
        ax.set_title("Coupon Adoption")
        plt.show()
        """),
        markdown("""
        ## Business Insight

        Coupons appear in **477 transactions (9.5%)**, while 4,523 (90.5%)
        occur without one. Adoption is limited, so management should test
        better targeting and distribution. This descriptive comparison cannot
        prove coupon effectiveness because it does not observe the same
        customer's counterfactual behavior or profit margin.
        """),
    ]

    cells += question(
        5,
        "How many sales transactions were recorded in each year?",
        "Compare annual business activity and identify longer-term growth or contraction patterns.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        annual_pipeline = [
            {"$group": {"_id": {"$year": "$saleDate"}, "Total Transactions": {"$sum": 1}}},
            {"$sort": {"_id": 1}},
        ]
        annual_df = results_frame(sales.aggregate(annual_pipeline), {"_id": "Year"})
        annual_df["Year-over-Year Change (%)"] = annual_df["Total Transactions"].pct_change() * 100
        display(annual_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        ax = sns.lineplot(data=annual_df, x="Year", y="Total Transactions", marker="o", linewidth=2.5, color=COLORS[0])
        ax.set(title="Annual Transaction Volume", xlabel="Year", ylabel="Transactions")
        ax.set_xticks(annual_df["Year"])
        for row in annual_df.itertuples(index=False):
            ax.annotate(f"{row[1]:,}", (row.Year, row[1]), xytext=(0, 8), textcoords="offset points", ha="center")
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        Annual volume remains close to 1,000 transactions. It falls from 991 in
        2013 to 941 in 2014, then recovers to a dataset high of **1,052 in
        2017**. The overall pattern indicates modest activity growth rather than
        a sharp structural change; revenue trends should also be checked before
        making growth claims.
        """),
    ]

    cells += question(
        6,
        "How many sales transactions were recorded in each month, and are there seasonal variations?",
        "Identify recurring calendar-month demand patterns for staffing, inventory, and campaign timing.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        monthly_pipeline = [
            {"$group": {"_id": {"$month": "$saleDate"}, "Total Transactions": {"$sum": 1}}},
            {"$sort": {"_id": 1}},
        ]
        monthly_df = results_frame(sales.aggregate(monthly_pipeline), {"_id": "Month Number"})
        month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        monthly_df["Month"] = monthly_df["Month Number"].map(lambda month: month_names[int(month) - 1])
        display(monthly_df[["Month Number", "Month", "Total Transactions"]])
        """),
        markdown("## Code for Visualization"),
        code("""
        ax = sns.lineplot(data=monthly_df, x="Month", y="Total Transactions", marker="o", linewidth=2.5, color=COLORS[1])
        ax.set(title="Transactions by Calendar Month (All Years)", xlabel="Month", ylabel="Transactions")
        ax.axhline(monthly_df["Total Transactions"].mean(), color="#64748B", linestyle="--", label="Monthly average")
        ax.legend()
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        January and October tie for the highest volume at **444 transactions**;
        February is lowest at 359. Most months cluster near the mean of 417,
        suggesting only mild seasonality. February's shorter length partly
        explains its lower raw count, so a daily-rate comparison is advisable
        before reducing inventory or staffing.
        """),
    ]

    cells += question(
        7,
        "How many unique products are sold by the business, and what are their names?",
        "Describe the product portfolio and provide the product master list needed for inventory analysis.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        unique_products = sorted(sales.distinct("items.name"))
        product_catalog_df = pd.DataFrame({"Product": unique_products})
        product_catalog_df.index = np.arange(1, len(product_catalog_df) + 1)
        print(f"Number of unique products: {len(unique_products)}")
        display(product_catalog_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        fig, ax = plt.subplots(figsize=(8, 2.6))
        ax.axis("off")
        table = ax.table(cellText=[unique_products], colLabels=[f"Product {index}" for index in range(1, len(unique_products) + 1)], loc="center", cellLoc="center")
        table.auto_set_font_size(False)
        table.set_fontsize(9)
        table.scale(1, 1.8)
        ax.set_title("Product Portfolio: 7 Unique Products", pad=18, weight="bold")
        plt.show()
        """),
        markdown("""
        ## Business Insight

        The business sells **7 unique products**: backpack, binder, envelopes,
        laptop, notepad, pens, and printer paper. The portfolio is compact and
        concentrated around office/school supplies plus two higher-value
        categories. This simplifies assortment planning but can increase
        dependence on a few products.
        """),
    ]

    cells += question(
        8,
        "What is the average customer satisfaction rating of all customers in the dataset?",
        "Establish an overall service-quality benchmark on the dataset's five-point satisfaction scale.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        satisfaction_pipeline = [
            {"$group": {"_id": None, "Average Satisfaction": {"$avg": "$customer.satisfaction"}, "Responses": {"$sum": 1}}},
            {"$project": {"_id": 0, "Average Satisfaction": 1, "Responses": 1}},
        ]
        satisfaction_df = results_frame(sales.aggregate(satisfaction_pipeline))
        average_satisfaction = satisfaction_df.loc[0, "Average Satisfaction"]
        display(satisfaction_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        fig, ax = plt.subplots(figsize=(9, 2.5))
        ax.barh(["Average rating"], [average_satisfaction], color=COLORS[1], height=0.45)
        ax.barh(["Average rating"], [5 - average_satisfaction], left=[average_satisfaction], color="#E2E8F0", height=0.45)
        ax.set_xlim(0, 5)
        ax.set_xlabel("Satisfaction score (1-5)")
        ax.set_title(f"Overall Customer Satisfaction: {average_satisfaction:.2f} / 5")
        ax.text(average_satisfaction - 0.08, 0, f"{average_satisfaction:.2f}", ha="right", va="center", color="white", weight="bold")
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        Average satisfaction is **3.79 out of 5**, a generally positive result
        with meaningful room to improve. Because every transaction contributes
        equally, the next diagnostic step should segment satisfaction by store,
        channel, and transaction value to locate specific service gaps.
        """),
    ]

    cells += question(
        9,
        "Which products have the highest total quantity sold across all sales transactions?",
        "Rank product demand by units sold to inform replenishment and procurement priorities.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        product_quantity_pipeline = [
            {"$unwind": "$items"},
            {"$group": {"_id": "$items.name", "Total Quantity Sold": {"$sum": "$items.quantity"}}},
            {"$sort": {"Total Quantity Sold": -1}},
        ]
        product_quantity_df = results_frame(
            sales.aggregate(product_quantity_pipeline), {"_id": "Product"}
        )
        display(product_quantity_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        ax = sns.barplot(data=product_quantity_df, x="Total Quantity Sold", y="Product", hue="Product", palette="viridis", legend=False)
        ax.set(title="Products Ranked by Quantity Sold", xlabel="Units sold", ylabel="")
        for container in ax.containers:
            ax.bar_label(container, fmt="{:,.0f}", padding=3)
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        **Binders lead with 25,493 units**, narrowly ahead of envelopes at
        25,078; notepads rank third at 20,727. Laptops have the lowest unit
        volume (6,793) but, as the next analysis shows, unit demand does not
        equal financial contribution. High-volume stationery should receive
        dependable reorder points and safety-stock monitoring.
        """),
    ]

    cells += question(
        10,
        "Which products generated the highest total sales revenue across all sales transactions?",
        "Rank product financial contribution using price multiplied by quantity for every item line.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        product_revenue_pipeline = [
            {"$unwind": "$items"},
            {"$group": {"_id": "$items.name", "Total Revenue": {"$sum": {"$multiply": ["$items.price", "$items.quantity"]}}}},
            {"$sort": {"Total Revenue": -1}},
        ]
        product_revenue_df = results_frame(
            sales.aggregate(product_revenue_pipeline), {"_id": "Product"}
        )
        product_revenue_df["Revenue Share (%)"] = 100 * product_revenue_df["Total Revenue"] / product_revenue_df["Total Revenue"].sum()
        display(product_revenue_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        ax = sns.barplot(data=product_revenue_df, x="Total Revenue", y="Product", hue="Product", palette="mako", legend=False)
        ax.set(title="Product Revenue Contribution", xlabel="Revenue", ylabel="")
        currency_axis(ax, "x")
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        **Laptops generate $6.78 million—68.5% of total revenue**—despite having
        the lowest unit volume. Backpacks are a distant second at $817 thousand.
        The business is financially concentrated in laptops, making laptop
        availability, supplier reliability, pricing, returns, and margin
        controls strategically important. Revenue concentration also creates
        product-risk exposure.
        """),
    ]

    cells += question(
        11,
        "Which store locations generated the highest total sales revenue?",
        "Compare store performance using item-level revenue rather than transaction volume alone.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        store_revenue_pipeline = [
            {"$unwind": "$items"},
            {"$group": {"_id": "$storeLocation", "Total Revenue": {"$sum": {"$multiply": ["$items.price", "$items.quantity"]}}}},
            {"$sort": {"Total Revenue": -1}},
        ]
        store_revenue_df = results_frame(
            sales.aggregate(store_revenue_pipeline), {"_id": "Store Location"}
        )
        store_revenue_df["Revenue Share (%)"] = 100 * store_revenue_df["Total Revenue"] / store_revenue_df["Total Revenue"].sum()
        display(store_revenue_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        ax = sns.barplot(data=store_revenue_df, x="Total Revenue", y="Store Location", hue="Store Location", palette="crest", legend=False)
        ax.set(title="Revenue by Store Location", xlabel="Revenue", ylabel="")
        currency_axis(ax, "x")
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        **Denver leads with $2.92 million (29.5%)**, followed by Seattle at
        $2.26 million. San Diego contributes the least at $673 thousand. The
        ranking broadly follows transaction volume, but store evaluation should
        also use average basket value and profit margin before allocating
        investment.
        """),
    ]

    cells += question(
        12,
        "How much total sales revenue was generated through each purchase method?",
        "Measure financial contribution by channel and compare it with channel transaction volume.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        method_revenue_pipeline = [
            {"$unwind": "$items"},
            {"$group": {"_id": "$purchaseMethod", "Total Revenue": {"$sum": {"$multiply": ["$items.price", "$items.quantity"]}}}},
            {"$sort": {"Total Revenue": -1}},
        ]
        method_revenue_df = results_frame(
            sales.aggregate(method_revenue_pipeline), {"_id": "Purchase Method"}
        )
        method_revenue_df["Revenue Share (%)"] = 100 * method_revenue_df["Total Revenue"] / method_revenue_df["Total Revenue"].sum()
        display(method_revenue_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        ax = sns.barplot(data=method_revenue_df, x="Purchase Method", y="Total Revenue", hue="Purchase Method", palette=COLORS[:3], legend=False)
        ax.set(title="Revenue by Purchase Method", xlabel="", ylabel="Revenue")
        currency_axis(ax)
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        In-store purchases generate **$5.62 million (56.8%)**, online purchases
        $3.16 million (32.0%), and phone purchases $1.11 million (11.2%). Revenue
        shares closely mirror transaction shares, implying broadly similar
        average baskets across channels. Channel profitability and fulfillment
        costs are still required for investment decisions.
        """),
    ]

    cells += question(
        13,
        "What is the average transaction value for each store location?",
        "Compare customer spend per purchase independently of store traffic volume.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        transaction_value_stages = [
            {"$unwind": "$items"},
            {"$group": {
                "_id": "$_id",
                "storeLocation": {"$first": "$storeLocation"},
                "saleDate": {"$first": "$saleDate"},
                "transactionValue": {"$sum": {"$multiply": ["$items.price", "$items.quantity"]}},
            }},
        ]

        store_average_pipeline = [
            *transaction_value_stages,
            {"$group": {"_id": "$storeLocation", "Average Transaction Value": {"$avg": "$transactionValue"}, "Transactions": {"$sum": 1}}},
            {"$sort": {"Average Transaction Value": -1}},
        ]
        store_average_df = results_frame(
            sales.aggregate(store_average_pipeline), {"_id": "Store Location"}
        )
        display(store_average_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        ax = sns.barplot(data=store_average_df, x="Average Transaction Value", y="Store Location", hue="Store Location", palette="flare", legend=False)
        ax.set(title="Average Transaction Value by Store", xlabel="Average transaction value", ylabel="")
        currency_axis(ax, "x")
        for container in ax.containers:
            ax.bar_label(container, labels=[f"${value:,.0f}" for value in container.datavalues], padding=3)
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        **Austin has the highest average transaction value at $2,138**, followed
        by New York at $2,028. Denver, despite leading volume and revenue, has
        the lowest store average at $1,886. Denver's opportunity is basket
        growth, while Austin's higher-spend buying patterns could be studied and
        adapted elsewhere.
        """),
    ]

    cells += question(
        14,
        "Which products generated the highest sales revenue from transactions where a coupon was used?",
        "Identify which products receive the largest promotional revenue exposure and guide future campaign design.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        coupon_product_pipeline = [
            {"$match": {"couponUsed": True}},
            {"$unwind": "$items"},
            {"$group": {"_id": "$items.name", "Coupon Revenue": {"$sum": {"$multiply": ["$items.price", "$items.quantity"]}}}},
            {"$sort": {"Coupon Revenue": -1}},
        ]
        coupon_product_df = results_frame(
            sales.aggregate(coupon_product_pipeline), {"_id": "Product"}
        )
        coupon_product_df["Coupon Revenue Share (%)"] = 100 * coupon_product_df["Coupon Revenue"] / coupon_product_df["Coupon Revenue"].sum()
        display(coupon_product_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        ax = sns.barplot(data=coupon_product_df, x="Coupon Revenue", y="Product", hue="Product", palette="rocket", legend=False)
        ax.set(title="Product Revenue in Coupon Transactions", xlabel="Revenue", ylabel="")
        currency_axis(ax, "x")
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        Laptops contribute **$663.7 thousand** of coupon-transaction revenue,
        far more than any other product. Because laptops already dominate total
        revenue, this does not prove coupons cause laptop purchases. Future
        campaigns should measure incremental lift, gross margin, and redemption
        by targeted versus control groups before expanding discounts.
        """),
    ]

    cells += question(
        15,
        "What is the average selling price of each product?",
        "Describe observed pricing by product to support positioning, pricing review, and assortment decisions.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        average_price_pipeline = [
            {"$unwind": "$items"},
            {"$group": {"_id": "$items.name", "Average Selling Price": {"$avg": "$items.price"}, "Item Lines": {"$sum": 1}}},
            {"$sort": {"Average Selling Price": -1}},
        ]
        average_price_df = results_frame(
            sales.aggregate(average_price_pipeline), {"_id": "Product"}
        )
        display(average_price_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        ax = sns.barplot(data=average_price_df, x="Average Selling Price", y="Product", hue="Product", palette="viridis", legend=False)
        ax.set(title="Average Observed Selling Price by Product", xlabel="Average selling price", ylabel="")
        currency_axis(ax, "x")
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        Laptops average **$992.15 per item line**, while backpacks average
        $118.41. All stationery products average below $43. This price gap
        explains why laptop revenue dominates despite lower unit demand. The
        metric is the unweighted mean of observed line prices; a
        quantity-weighted price may be useful for a separate pricing study.
        """),
    ]

    cells += question(
        16,
        "How can we calculate the total value of each sales transaction using MongoDB Aggregation?",
        "Generate a derived monetary value for every transaction as a foundation for spending analysis and segmentation.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        transaction_value_pipeline = [
            *transaction_value_stages,
            {"$sort": {"transactionValue": -1}},
        ]
        transaction_value_results = list(sales.aggregate(transaction_value_pipeline))
        transaction_value_df = results_frame(transaction_value_results).rename(columns={
            "_id": "Transaction ID",
            "storeLocation": "Store Location",
            "saleDate": "Sale Date",
            "transactionValue": "Transaction Value",
        })
        display(transaction_value_df.head(10))
        display(transaction_value_df["Transaction Value"].describe().to_frame("Value"))
        """),
        markdown("## Code for Visualization"),
        code("""
        top_transactions = transaction_value_df.head(10).copy()
        top_transactions["Transaction"] = top_transactions["Transaction ID"].astype(str).str[-6:]
        ax = sns.barplot(data=top_transactions, x="Transaction Value", y="Transaction", hue="Store Location", dodge=False, palette="tab10")
        ax.set(title="Top 10 Transactions by Value", xlabel="Transaction value", ylabel="Transaction ID (last 6 characters)")
        currency_axis(ax, "x")
        ax.legend(title="Store", bbox_to_anchor=(1.02, 1), loc="upper left")
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        The aggregation produces one value for each of the 5,000 transaction
        documents. Values range from **$5.00 to $9,385.19**, with a mean of
        $1,978.91 and median near $1,070.09. The mean exceeding the median
        indicates a right-skewed distribution driven by a smaller number of
        high-value baskets.
        """),
    ]

    cells += question(
        17,
        "How many sales transactions are classified as High Value and Low Value based on their transaction amount?",
        "Create an interpretable binary customer-spend segment for targeted reporting and campaigns.",
    )
    cells += [
        markdown("""
        ## Classification Rule

        A transaction is classified as **High Value** when its total is at least
        **$1,000**; otherwise it is **Low Value**. The threshold is stated
        explicitly so the result is reproducible and can be changed as the
        business definition evolves.
        """),
        markdown("## Code for Query"),
        code("""
        HIGH_VALUE_THRESHOLD = 1_000
        value_class_pipeline = [
            *transaction_value_stages,
            {"$project": {"Value Class": {"$cond": [{"$gte": ["$transactionValue", HIGH_VALUE_THRESHOLD]}, "High Value", "Low Value"]}}},
            {"$group": {"_id": "$Value Class", "Total Transactions": {"$sum": 1}}},
            {"$sort": {"Total Transactions": -1}},
        ]
        value_class_df = results_frame(
            sales.aggregate(value_class_pipeline), {"_id": "Value Class"}
        )
        value_class_df["Share (%)"] = 100 * value_class_df["Total Transactions"] / total_transactions
        display(value_class_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        fig, ax = plt.subplots(figsize=(7, 5))
        ax.pie(value_class_df["Total Transactions"], labels=value_class_df["Value Class"], autopct="%1.1f%%", startangle=90, colors=[COLORS[0], "#CBD5E1"], wedgeprops={"width": 0.45, "edgecolor": "white"})
        ax.set_title("Transaction Value Classification ($1,000 Threshold)")
        plt.show()
        """),
        markdown("""
        ## Business Insight

        At the stated threshold, **2,598 transactions (52.0%) are High Value**
        and 2,402 (48.0%) are Low Value. The near-even split is useful for
        comparing behavior between segments. For production use, management
        should set the threshold using contribution margin, customer lifetime
        value, or a percentile-based rule rather than convenience alone.
        """),
    ]

    cells += question(
        18,
        "How are sales transactions distributed across different transaction value ranges?",
        "Replace the binary split with more detailed spend bands to reveal the shape of customer purchasing behavior.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        value_boundaries = [0, 500, 1_000, 2_000, 5_000, 10_000, 20_000]
        value_range_pipeline = [
            *transaction_value_stages,
            {"$bucket": {
                "groupBy": "$transactionValue",
                "boundaries": value_boundaries,
                "default": 20_000,
                "output": {"Total Transactions": {"$sum": 1}},
            }},
            {"$sort": {"_id": 1}},
        ]
        value_range_df = results_frame(
            sales.aggregate(value_range_pipeline), {"_id": "Lower Boundary"}
        )
        labels = {
            0: "$0-$499", 500: "$500-$999", 1_000: "$1,000-$1,999",
            2_000: "$2,000-$4,999", 5_000: "$5,000-$9,999", 10_000: "$10,000-$19,999",
            20_000: "$20,000+",
        }
        value_range_df["Value Range"] = value_range_df["Lower Boundary"].map(labels)
        value_range_df["Share (%)"] = 100 * value_range_df["Total Transactions"] / total_transactions
        display(value_range_df[["Value Range", "Total Transactions", "Share (%)"]])
        """),
        markdown("## Code for Visualization"),
        code("""
        ax = sns.barplot(data=value_range_df, x="Total Transactions", y="Value Range", hue="Value Range", palette="Blues_r", legend=False)
        ax.set(title="Distribution of Transaction Values", xlabel="Transactions", ylabel="")
        for container in ax.containers:
            ax.bar_label(container, fmt="{:,.0f}", padding=3)
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        The largest band is **$0-$499 with 1,535 transactions (30.7%)**. A
        further 1,276 transactions fall between $2,000 and $4,999, and 562 are
        between $5,000 and $9,999. No transaction reaches $10,000. The
        multi-peaked distribution is consistent with a mix of low-price
        stationery baskets and laptop-heavy purchases.
        """),
    ]

    cells += question(
        19,
        "How can multiple business summaries be generated simultaneously using MongoDB's `$facet` stage?",
        "Produce store, channel, and coupon summaries in one database round trip for efficient reporting.",
    )
    cells += [
        markdown("## Code for Query"),
        code("""
        facet_pipeline = [
            {"$facet": {
                "Transactions by Purchase Method": [
                    {"$group": {"_id": "$purchaseMethod", "Transactions": {"$sum": 1}}},
                    {"$sort": {"Transactions": -1}},
                ],
                "Transactions by Store": [
                    {"$group": {"_id": "$storeLocation", "Transactions": {"$sum": 1}}},
                    {"$sort": {"Transactions": -1}},
                ],
                "Coupon Usage": [
                    {"$group": {"_id": "$couponUsed", "Transactions": {"$sum": 1}}},
                    {"$sort": {"Transactions": -1}},
                ],
            }}
        ]
        facet_result = list(sales.aggregate(facet_pipeline))[0]
        facet_method_df = results_frame(facet_result["Transactions by Purchase Method"], {"_id": "Purchase Method"})
        facet_store_df = results_frame(facet_result["Transactions by Store"], {"_id": "Store Location"})
        facet_coupon_df = results_frame(facet_result["Coupon Usage"], {"_id": "Coupon Used"})
        facet_coupon_df["Coupon Used"] = facet_coupon_df["Coupon Used"].map({True: "Used", False: "Not used"})

        print("Purchase methods")
        display(facet_method_df)
        print("Stores")
        display(facet_store_df)
        print("Coupon usage")
        display(facet_coupon_df)
        """),
        markdown("## Code for Visualization"),
        code("""
        fig, axes = plt.subplots(1, 3, figsize=(16, 4.5))
        sns.barplot(data=facet_method_df, x="Purchase Method", y="Transactions", hue="Purchase Method", palette=COLORS[:3], legend=False, ax=axes[0])
        sns.barplot(data=facet_store_df, x="Transactions", y="Store Location", hue="Store Location", palette="crest", legend=False, ax=axes[1])
        sns.barplot(data=facet_coupon_df, x="Coupon Used", y="Transactions", hue="Coupon Used", palette=["#CBD5E1", COLORS[2]], legend=False, ax=axes[2])
        axes[0].set_title("Purchase Methods")
        axes[1].set_title("Stores")
        axes[2].set_title("Coupon Usage")
        for axis in axes:
            axis.set_xlabel("")
        plt.suptitle("Three Business Summaries from One $facet Query", weight="bold", y=1.02)
        plt.tight_layout()
        plt.show()
        """),
        markdown("""
        ## Business Insight

        A single `$facet` pipeline reproduces three independent summaries while
        scanning the source collection once. This pattern is well suited to
        dashboard APIs because it reduces client/server round trips and keeps
        report components based on the same data snapshot. Very large facets
        still require careful memory and index planning.
        """),
    ]

    cells += question(
        20,
        "How can an Executive Business Dashboard be created using MongoDB Aggregation and Python?",
        "Consolidate headline KPIs and key performance comparisons into one decision-oriented management view.",
    )
    cells += [
        markdown("## Code for Executive Business Dashboard"),
        code("""
        dashboard_pipeline = [
            {"$facet": {
                "Transaction Count": [{"$count": "value"}],
                "Total Revenue": [
                    {"$unwind": "$items"},
                    {"$group": {"_id": None, "value": {"$sum": {"$multiply": ["$items.price", "$items.quantity"]}}}},
                ],
                "Average Satisfaction": [
                    {"$group": {"_id": None, "value": {"$avg": "$customer.satisfaction"}}},
                ],
                "Store Revenue": [
                    {"$unwind": "$items"},
                    {"$group": {"_id": "$storeLocation", "value": {"$sum": {"$multiply": ["$items.price", "$items.quantity"]}}}},
                    {"$sort": {"value": -1}},
                ],
                "Purchase Methods": [
                    {"$group": {"_id": "$purchaseMethod", "value": {"$sum": 1}}},
                    {"$sort": {"value": -1}},
                ],
                "Coupon Usage": [
                    {"$group": {"_id": "$couponUsed", "value": {"$sum": 1}}},
                    {"$sort": {"value": -1}},
                ],
            }}
        ]
        dashboard = list(sales.aggregate(dashboard_pipeline))[0]

        dashboard_transactions = dashboard["Transaction Count"][0]["value"]
        dashboard_revenue = as_number(dashboard["Total Revenue"][0]["value"])
        dashboard_satisfaction = as_number(dashboard["Average Satisfaction"][0]["value"])
        dashboard_store_df = results_frame(dashboard["Store Revenue"], {"_id": "Store", "value": "Revenue"})
        dashboard_method_df = results_frame(dashboard["Purchase Methods"], {"_id": "Method", "value": "Transactions"})
        dashboard_coupon_df = results_frame(dashboard["Coupon Usage"], {"_id": "Coupon", "value": "Transactions"})
        dashboard_coupon_df["Coupon"] = dashboard_coupon_df["Coupon"].map({True: "Used", False: "Not used"})

        fig = plt.figure(figsize=(16, 11), constrained_layout=True)
        grid = fig.add_gridspec(3, 2, height_ratios=[0.48, 1, 1])

        kpi_ax = fig.add_subplot(grid[0, :])
        kpi_ax.axis("off")
        kpi_ax.text(0.17, 0.62, f"{dashboard_transactions:,}", ha="center", fontsize=27, weight="bold", color=COLORS[0])
        kpi_ax.text(0.17, 0.20, "Transactions", ha="center", fontsize=11, color="#475569")
        kpi_ax.text(0.50, 0.62, f"${dashboard_revenue / 1_000_000:.2f}M", ha="center", fontsize=27, weight="bold", color=COLORS[1])
        kpi_ax.text(0.50, 0.20, "Total Revenue", ha="center", fontsize=11, color="#475569")
        kpi_ax.text(0.83, 0.62, f"{dashboard_satisfaction:.2f}/5", ha="center", fontsize=27, weight="bold", color=COLORS[2])
        kpi_ax.text(0.83, 0.20, "Average Satisfaction", ha="center", fontsize=11, color="#475569")

        store_ax = fig.add_subplot(grid[1, 0])
        sns.barplot(data=dashboard_store_df, x="Revenue", y="Store", hue="Store", palette="crest", legend=False, ax=store_ax)
        store_ax.set_title("Store Revenue")
        currency_axis(store_ax, "x")

        method_ax = fig.add_subplot(grid[1, 1])
        sns.barplot(data=dashboard_method_df, x="Method", y="Transactions", hue="Method", palette=COLORS[:3], legend=False, ax=method_ax)
        method_ax.set_title("Purchase Method Distribution")
        method_ax.set_xlabel("")

        coupon_ax = fig.add_subplot(grid[2, 0])
        coupon_ax.pie(dashboard_coupon_df["Transactions"], labels=dashboard_coupon_df["Coupon"], autopct="%1.1f%%", startangle=90, colors=["#CBD5E1", COLORS[2]], wedgeprops={"width": 0.45, "edgecolor": "white"})
        coupon_ax.set_title("Coupon Usage")

        satisfaction_ax = fig.add_subplot(grid[2, 1])
        satisfaction_ax.barh(["Satisfaction"], [dashboard_satisfaction], color=COLORS[1], height=0.42)
        satisfaction_ax.barh(["Satisfaction"], [5 - dashboard_satisfaction], left=[dashboard_satisfaction], color="#E2E8F0", height=0.42)
        satisfaction_ax.set_xlim(0, 5)
        satisfaction_ax.set_title("Customer Satisfaction vs. Maximum")
        satisfaction_ax.set_xlabel("Rating")
        satisfaction_ax.text(dashboard_satisfaction - 0.08, 0, f"{dashboard_satisfaction:.2f}", ha="right", va="center", color="white", weight="bold")

        fig.suptitle("Executive Sales Dashboard | sample_supplies", fontsize=20, weight="bold")
        plt.show()
        """),
        markdown("""
        ## Executive Interpretation

        The dashboard summarizes **5,000 transactions**, **$9.89 million in
        revenue**, and **3.79/5 average satisfaction**. Denver is the largest
        revenue contributor, in-store is the dominant sales channel, and coupon
        use remains below 10%. Together, these KPIs show a stable retail base
        with opportunities in basket growth, targeted promotion, and service
        improvement.
        """),
        markdown("""
        # Conclusions and Actionable Recommendations

        1. **Protect laptop availability and margin.** Laptops generate 68.5% of
           revenue. Use supplier diversification, demand monitoring, and margin
           controls to reduce concentration risk.
        2. **Match resources to store demand.** Denver and Seattle need the
           strongest replenishment and operational capacity. Diagnose San
           Diego's lower activity before changing its footprint.
        3. **Grow Denver's basket value.** Denver leads volume but has the lowest
           average transaction value. Test bundles and cross-sell prompts based
           on Austin's higher-value baskets.
        4. **Maintain an omnichannel strategy.** In-store remains largest, while
           online represents nearly one-third of activity and revenue. Optimize
           fulfillment and customer experience rather than shifting resources
           using transaction counts alone.
        5. **Evaluate coupons experimentally.** Coupon adoption is 9.5%, and
           coupon revenue is heavily laptop-driven. Use targeted/control groups
           and measure incremental gross profit before scaling discounts.
        6. **Improve satisfaction diagnostically.** Segment the 3.79/5 rating by
           store, channel, and spend band, then address the lowest-performing
           customer journeys.

        ## Analytical Limitations

        The dataset contains no cost, profit, inventory, return, or customer
        identifier suitable for longitudinal analysis. Therefore, revenue is
        not profit, transaction records are not necessarily unique customers,
        and coupon comparisons are associative rather than causal. Calendar
        month totals also do not adjust for different month lengths.
        """),
        markdown("""
        # References

        - [Course assignment and sample case study](https://github.com/Sainadh-Bahadursha/MongoDB_EDA_Case_Study)
        - [MongoDB sample datasets repository](https://github.com/neelabalan/mongodb-sample-dataset)
        - [MongoDB Aggregation Pipeline documentation](https://www.mongodb.com/docs/manual/core/aggregation-pipeline/)
        - [PyMongo documentation](https://pymongo.readthedocs.io/)
        """),
    ]

    notebook.cells = cells
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    nbf.write(notebook, OUTPUT)
    print(f"Wrote {OUTPUT} with {len(cells)} cells")


if __name__ == "__main__":
    main()
