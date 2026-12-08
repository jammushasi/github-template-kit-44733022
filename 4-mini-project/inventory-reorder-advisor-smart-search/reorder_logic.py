"""Pandas-only logic for the Inventory Reorder Advisor.

Every count, quantity, cost, flag and filter is calculated here.
The LLM never performs these calculations.
"""

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = [
    "sku", "product_name", "supplier", "stock_on_hand",
    "avg_daily_sales", "lead_time_days", "unit_cost",
]
TEXT_COLUMNS = ["sku", "product_name", "supplier"]
NUMERIC_COLUMNS = ["stock_on_hand", "avg_daily_sales", "lead_time_days", "unit_cost"]
COVER_DAYS = 7  # extra days of cover added on top of lead time when sizing an order


class DataValidationError(ValueError):
    """The uploaded file cannot be used at all."""


def validate_inventory(raw: pd.DataFrame):
    """Return (clean_rows, data_error_rows). Row-level problems are separated, not fatal."""
    if raw is None or raw.empty:
        raise DataValidationError("The file is empty. Upload a CSV with a header and inventory rows.")

    df = raw.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise DataValidationError("Missing required column(s): " + ", ".join(missing))

    df = df[REQUIRED_COLUMNS].copy()

    for col in TEXT_COLUMNS:
        df[col] = df[col].fillna("").astype(str).str.strip()
    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    checks = {
        "blank sku, product or supplier": (df[TEXT_COLUMNS] == "").any(axis=1),
        "non-numeric value": df[NUMERIC_COLUMNS].isna().any(axis=1),
        "negative stock (data error)": df["stock_on_hand"] < 0,
        "negative sales, lead time or cost": (
            (df["avg_daily_sales"] < 0) | (df["lead_time_days"] < 0) | (df["unit_cost"] < 0)
        ),
    }
    reason = pd.Series("", index=df.index)
    for label, mask in checks.items():
        reason = reason.where(~mask, reason + label + "; ")

    bad = reason != ""
    data_errors = df.loc[bad].assign(problem=reason[bad].str.rstrip("; ")).reset_index(drop=True)
    clean = df.loc[~bad].reset_index(drop=True)
    return clean, data_errors


def compute_reorder(clean: pd.DataFrame) -> pd.DataFrame:
    """Add days of stock left, reorder quantity, line cost and urgency. All pandas/numpy."""
    df = clean.copy()
    sales = df["avg_daily_sales"]
    has_sales = sales > 0

    days_raw = pd.Series(np.nan, index=df.index)  # zero sales -> no days value
    days_raw[has_sales] = df.loc[has_sales, "stock_on_hand"] / sales[has_sales]

    target_stock = (df["lead_time_days"] + COVER_DAYS) * sales
    qty = np.ceil(np.maximum(target_stock - df["stock_on_hand"], 0))
    qty = qty.where(has_sales, 0).astype(int)

    flagged = has_sales & (days_raw < df["lead_time_days"])
    amber = has_sales & (days_raw < df["lead_time_days"] + COVER_DAYS)
    urgency = np.select(
        [~has_sales, flagged, amber],
        ["No sales", "Red", "Amber"],
        default="Green",
    )

    df["days_of_stock_left"] = days_raw.round(1)
    df["reorder_qty"] = qty
    df["line_cost"] = (qty * df["unit_cost"]).round(2)
    df["urgency"] = urgency
    return df


def reorder_list(result: pd.DataFrame) -> pd.DataFrame:
    """Flagged items only (urgency Red), most urgent first."""
    flagged = result[result["urgency"] == "Red"]
    return flagged.sort_values("days_of_stock_left").reset_index(drop=True)


def supplier_summary(flagged: pd.DataFrame) -> pd.DataFrame:
    return (
        flagged.groupby("supplier", as_index=False)
        .agg(items=("sku", "count"), total_units=("reorder_qty", "sum"), total_cost=("line_cost", "sum"))
        .round({"total_cost": 2})
    )


def build_supplier_groups(flagged: pd.DataFrame) -> dict:
    """One group per supplier, containing only that supplier's flagged items."""
    groups = {}
    for supplier, g in flagged.groupby("supplier", sort=True):
        groups[supplier] = {
            "items": g[["sku", "product_name", "reorder_qty", "unit_cost", "line_cost", "urgency"]]
            .to_dict("records"),
            "total_units": int(g["reorder_qty"].sum()),
            "total_cost": round(float(g["line_cost"].sum()), 2),
        }
    return groups


def format_items_block(group: dict) -> str:
    """Numbers for the email come from here, never from the LLM."""
    lines = [
        f"- {it['product_name']} (SKU {it['sku']}): {it['reorder_qty']} units at "
        f"INR {it['unit_cost']:,.2f} each, line total INR {it['line_cost']:,.2f}"
        for it in group["items"]
    ]
    lines.append(f"Total units: {group['total_units']}")
    lines.append(f"Total cost: INR {group['total_cost']:,.2f}")
    return "\n".join(lines)


def top_urgent_rows(flagged: pd.DataFrame, n: int = 5) -> list:
    """Only the fields the summary prompt needs."""
    return flagged.head(n)[["product_name", "supplier", "urgency"]].to_dict("records")


def search_rows(result: pd.DataFrame, query: str, field: str = "All fields") -> pd.DataFrame:
    """Search any original or calculated field; selected numeric fields match exactly."""
    query = (query or "").strip().casefold()
    if not query:
        return result
    if field in result.columns:
        series = result[field]
        if pd.api.types.is_numeric_dtype(series):
            try: return result[series.eq(float(query))]
            except ValueError: return result.iloc[0:0]
        return result[series.astype(str).str.casefold().str.contains(query, regex=False)]
    mask = pd.Series(False, index=result.index)
    for col in result.columns:
        mask |= result[col].astype(str).str.casefold().str.contains(query, regex=False)
    return result[mask]
