"""Fundamental analysis capability package."""
from .analysis import (FundamentalAnalysisError, calculate_ratios, analyze_earnings_quality,
                       compare_peers, analyze_company_context)
from .mapping import map_statement_rows
from .periods import validate_statement_context
from .provenance import metric_provenance
__all__=["FundamentalAnalysisError","calculate_ratios","analyze_earnings_quality",
         "compare_peers","analyze_company_context","map_statement_rows",
         "validate_statement_context","metric_provenance"]

from .normalization import FinancialNormalizationError, normalize_financial_record
from .point_in_time import select_point_in_time_records, build_point_in_time_features
