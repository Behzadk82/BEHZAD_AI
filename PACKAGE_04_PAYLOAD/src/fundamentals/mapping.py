"""Canonical account mapping with explicit unmapped-row preservation."""
from __future__ import annotations
import re, unicodedata

class MappingInputError(ValueError): pass

CANONICAL_ALIASES = {
 "revenue": ("revenue", "sales", "net_sales", "درآمد", "درآمدهای عملیاتی", "فروش خالص"),
 "cost_of_goods_sold": ("cost_of_goods_sold", "cost_of_sales", "cost_of_revenue", "بهای تمام شده درآمدهای عملیاتی", "بهای تمام شده فروش"),
 "gross_profit": ("gross_profit", "gross_profit_loss", "سود ناخالص"),
 "operating_income": ("operating_income", "operating_profit", "سود عملیاتی"),
 "net_income": ("net_income", "profit_for_period", "profit_loss", "سود خالص", "سود (زیان) خالص"),
 "total_assets": ("total_assets", "جمع دارایی ها", "جمع دارایی‌ها"),
 "current_assets": ("current_assets", "دارایی های جاری", "دارایی‌های جاری"),
 "non_current_assets": ("non_current_assets", "دارایی های غیرجاری", "دارایی‌های غیرجاری"),
 "total_liabilities": ("total_liabilities", "جمع بدهی ها", "جمع بدهی‌ها"),
 "current_liabilities": ("current_liabilities", "بدهی های جاری", "بدهی‌های جاری"),
 "total_equity": ("total_equity", "equity", "حقوق مالکانه", "جمع حقوق صاحبان سهام"),
 "cash_and_equivalents": ("cash_and_equivalents", "cash", "وجه نقد", "موجودی نقد"),
 "accounts_receivable": ("accounts_receivable", "trade_receivables", "دریافتنی های تجاری", "حساب های دریافتنی"),
 "inventory": ("inventory", "inventories", "موجودی مواد و کالا", "موجودی کالا"),
 "operating_cash_flow": ("operating_cash_flow", "net_cash_from_operating_activities", "خالص جریان وجه نقد فعالیت های عملیاتی"),
 "capital_expenditure": ("capital_expenditure", "capex", "خرید دارایی ثابت مشهود"),
 "interest_expense": ("interest_expense", "finance_costs", "هزینه مالی"),
 "shares_outstanding": ("shares_outstanding", "number_of_shares", "تعداد سهام"),
 "dividends_paid": ("dividends_paid", "cash_dividends", "سود سهام پرداختی"),
}

def normalize_label(value):
    s=unicodedata.normalize("NFKC", str(value or "")).replace("ي","ی").replace("ك","ک")
    s=s.replace("‌"," ").replace("ـ","").strip().lower()
    return re.sub(r"[\s\-_/()（）]+", "", s)

_ALIAS_TO_CANONICAL = {normalize_label(alias): key for key, aliases in CANONICAL_ALIASES.items() for alias in aliases}

def map_statement_rows(rows, *, label_key="label", value_key="value"):
    if not isinstance(rows, (list, tuple)): raise MappingInputError("rows must be a list")
    mapped=[]
    for i,row in enumerate(rows):
        if not isinstance(row,dict): raise MappingInputError(f"rows[{i}] must be a dictionary")
        label=row.get(label_key)
        if label is None: raise MappingInputError(f"rows[{i}] missing {label_key}")
        canonical=_ALIAS_TO_CANONICAL.get(normalize_label(label))
        item={"source_row_index":i,"source_label":str(label),"canonical_concept":canonical,
              "value":row.get(value_key),"mapping_status":"mapped" if canonical else "unmapped",
              "raw_row":dict(row)}
        mapped.append(item)
    return {"rows":mapped,"mapped_count":sum(x["mapping_status"]=="mapped" for x in mapped),
            "unmapped_count":sum(x["mapping_status"]=="unmapped" for x in mapped),
            "unmapped_rows_preserved":True}
