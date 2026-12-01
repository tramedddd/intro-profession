"""Sales analysis for practice 3. Run with the supplied ZIP, LGD, or exported CSV."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from read_lgd import FIELDS, transactions

CSV_COLUMNS = {
    "Code": "code", "Чек": "code", "ClientID": "client", "Клиент": "client",
    "Item": "item", "Товар": "item", "ItemGroup": "group", "Товарная группа": "group",
    "Quantity": "quantity", "Кол-во": "quantity", "Amount": "amount", "Сумма": "amount",
    "TrDte": "date", "Дата продажи": "date",
}


DIMENSIONS = ["code", "client", "item", "group"]


def load_sales(path):
    if path.suffix.lower() == ".csv":
        data = pd.read_csv(path, sep=None, engine="python",
                           encoding="utf-8-sig", na_values=["?"]).rename(columns=CSV_COLUMNS)
        for column in ("amount", "quantity"):
            data[column] = pd.to_numeric(data[column].astype(str).str.replace(",", "."))
        data["date"] = pd.to_datetime(data["date"], format="mixed", dayfirst=True)
    else:
        data = pd.DataFrame.from_records(transactions(path), columns=FIELDS)
        # The supplied LGD stores consecutive repeated string values as -1 offsets.
        data[DIMENSIONS] = data[DIMENSIONS].ffill()
        data["date"] = pd.to_datetime(data.pop("date_serial"), unit="D", origin="1899-12-30")
    data["date"] = data["date"].dt.normalize()
    return data


def product_totals(sales):
    return sales.groupby("item").agg(quantity=("quantity", "sum"), amount=("amount", "sum"))


def segments(sales, totals):
    ranked = totals.reset_index().sort_values(["amount", "item"], ascending=[False, True])
    ranked = ranked.set_index("item")
    ranked["cumulative_share"] = ranked["amount"].cumsum() / ranked["amount"].sum()
    ranked["abc"] = np.select(
        [ranked["cumulative_share"].le(.80), ranked["cumulative_share"].lt(.95)],
        ["A", "B"], default="C",
    )
    quantities = sales.groupby("item")["quantity"]
    mean = quantities.mean()
    cv = quantities.std(ddof=1).fillna(0).div(mean.where(mean.gt(0))).mul(100)
    ranked["variation_pct"] = cv
    ranked["xyz"] = np.select(
        [ranked["variation_pct"].lt(10), ranked["variation_pct"].lt(25)],
        ["X", "Y"], default="Z",
    )
    return ranked


def matrix(segmented):
    return pd.crosstab(segmented["abc"], segmented["xyz"]).reindex(
        index=list("ABC"), columns=list("XYZ"), fill_value=0,
    )


def plot_sales(sales, top, destination):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    matplotlib.rcParams["svg.fonttype"] = "none"
    figure, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    labels = top.index.to_list()[::-1]
    values = top["amount"].to_numpy()[::-1] / 1_000_000
    axes[0].barh(labels, values, color="#247467")
    axes[0].set(title="Топ продаж за весь период", xlabel="Выручка, млн ₽")
    axes[0].grid(axis="x", alpha=.2)

    # On a logarithmic axis the median stays visible alongside large purchases.
    positive = sales.loc[sales["amount"].gt(0), "amount"]
    axes[1].boxplot(positive, orientation="horizontal", showfliers=False,
                    patch_artist=True, boxprops={"facecolor": "#a7d8cd", "color": "#247467"})
    axes[1].set(title="Размах суммы транзакции", xlabel="Рубли, логарифмическая шкала", yticks=[])
    axes[1].set_xscale("log")
    axes[1].grid(axis="x", alpha=.2)
    axes[1].text(.5, .82, f"Медиана {positive.median():,.0f} ₽ · усы 1,5×IQR",
                 transform=axes[1].transAxes, ha="center", color="#3f514d")
    figure.savefig(destination, metadata={"Date": None})
    plt.close(figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, default=Path("results"))
    parser.add_argument("--top", type=int, default=5)
    args = parser.parse_args()
    if args.top < 1:
        parser.error("--top должно быть положительным")
    args.out.mkdir(parents=True, exist_ok=True)

    sales = load_sales(args.input)
    last = sales["date"].max()
    cutoff = last - pd.DateOffset(months=6)
    recent = sales.loc[sales["date"].gt(cutoff)]
    all_totals, recent_totals = product_totals(sales), product_totals(recent)
    all_segments, recent_segments = segments(sales, all_totals), segments(recent, recent_totals)
    all_matrix, recent_matrix = matrix(all_segments), matrix(recent_segments)
    common = all_segments[["abc", "xyz"]].add_suffix("_all").join(
        recent_segments[["abc", "xyz"]].add_suffix("_recent"), how="inner",
    )
    changes = common.loc[common["abc_all"].ne(common["abc_recent"])
                         | common["xyz_all"].ne(common["xyz_recent"])].sort_index()

    customers = sales.groupby("client").agg(
        amount=("amount", "sum"), quantity=("quantity", "sum"), visits=("date", "nunique"),
    )
    one_visit = customers["visits"].eq(1)
    unit_prices = sales.loc[sales["quantity"].ne(0), ["item", "quantity", "amount"]].copy()
    unit_prices["price"] = unit_prices["amount"].div(unit_prices["quantity"]).round(2)
    prices = unit_prices.groupby("item").agg(
        simple_price=("price", "mean"), quantity=("quantity", "sum"), amount=("amount", "sum"),
    )
    prices["weighted_price"] = prices["amount"].div(prices["quantity"].where(prices["quantity"].ne(0)))

    top_all = all_segments[["quantity", "amount"]].head(args.top)
    top_recent = recent_segments[["quantity", "amount"]].head(args.top)
    for name, result in {
        "top_all": top_all, "top_6_months": top_recent, "abc_xyz_all": all_matrix,
        "abc_xyz_6_months": recent_matrix, "segment_changes": changes, "prices": prices.sort_index(),
        "statistics": sales[["quantity", "amount"]].describe(percentiles=[.25, .5, .75]),
    }.items():
        result.to_csv(args.out / f"{name}.csv", float_format="%.8f")

    plot_sales(sales, top_all, args.out / "sales.svg")

    summary = {
        "rows": len(sales),
        "first_date": sales["date"].min().date().isoformat(),
        "last_date": last.date().isoformat(),
        "recent_first_date": (cutoff + pd.Timedelta(days=1)).date().isoformat(),
        "recent_rows": len(recent),
        "products": len(all_totals),
        "product_groups": int(sales["group"].nunique()),
        "largest_group_by_rows": str(sales["group"].value_counts().idxmax()),
        "customers": len(customers),
        "customers_spent_at_most_100": int(customers["amount"].le(100).sum()),
        "one_visit_customers": int(one_visit.sum()),
        "mean_one_visit_total": round(float(customers.loc[one_visit, "amount"].mean()), 2),
        "customers_over_50_visits": int(customers["visits"].gt(50).sum()),
        "extreme_customers": int((customers["quantity"].ge(2000) | customers["amount"].ge(500000)).sum()),
        "simple_price_at_most_10": int(prices["simple_price"].le(10).sum()),
        "rows_over_200_units": int(sales["quantity"].gt(200).sum()),
        "max_transaction_quantity": int(sales["quantity"].max()),
        "max_transaction_amount": round(float(sales["amount"].max()), 2),
        "max_customer_amount": round(float(customers["amount"].max()), 2),
        "zero_quantity_rows": int(sales["quantity"].eq(0).sum()),
        "overall_weighted_price": round(float(unit_prices["amount"].sum() / unit_prices["quantity"].sum()), 2),
        "products_in_both_periods": len(common),
        "changed_segments": len(changes),
    }
    output = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    (args.out / "summary.json").write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
