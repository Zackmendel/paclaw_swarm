"""Business data analysis, tabular dataset parsing, and metrics calculation tools (Phase 11).

Provides tools for:
- load_and_inspect_csv
- analyze_business_dataset
- run_safe_data_query
- save_business_report
- list_business_reports
"""

import io
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd

from pa_agent.db import BusinessReport, DatasetRecord, SessionLocal

logger = logging.getLogger("analytics_tools")

# In-memory session cache for fast access to loaded DataFrames
_ACTIVE_DATASETS: Dict[str, pd.DataFrame] = {}


def _get_or_load_df(dataset_name_or_path: str) -> Optional[pd.DataFrame]:
    """Retrieves cached DataFrame or attempts to load from file path."""
    if dataset_name_or_path in _ACTIVE_DATASETS:
        return _ACTIVE_DATASETS[dataset_name_or_path]
    if os.path.exists(dataset_name_or_path):
        try:
            df = pd.read_csv(dataset_name_or_path)
            _ACTIVE_DATASETS[dataset_name_or_path] = df
            return df
        except Exception:
            return None
    # If only one dataset is currently active, return it as default
    if len(_ACTIVE_DATASETS) == 1:
        return next(iter(_ACTIVE_DATASETS.values()))
    return None


def load_and_inspect_csv(
    file_path_or_csv_text: str,
    dataset_name: Optional[str] = None,
    user_id: str = "default",
) -> Dict:
    """Loads a CSV dataset (from file path or raw CSV text), inspects schema, and previews data.

    Args:
        file_path_or_csv_text: Path to CSV file on disk or raw CSV string content.
        dataset_name: Optional custom name identifier for the dataset.
        user_id: User identifier.
    """
    logger.info(f"[LOAD CSV] Source: {file_path_or_csv_text[:50]}...")
    name = dataset_name or f"dataset_{uuid.uuid4().hex[:8]}"

    try:
        if os.path.exists(file_path_or_csv_text):
            df = pd.read_csv(file_path_or_csv_text)
            file_path = file_path_or_csv_text
        else:
            df = pd.read_csv(io.StringIO(file_path_or_csv_text.strip()))
            file_path = None

        _ACTIVE_DATASETS[name] = df
        if file_path:
            _ACTIVE_DATASETS[file_path] = df

        columns_list = list(df.columns)
        row_count = len(df)
        dtypes_dict = {col: str(dtype) for col, dtype in df.dtypes.items()}
        preview_records = df.head(3).to_dict(orient="records")

        # Persist to database
        session = SessionLocal()
        try:
            record = DatasetRecord(
                id=str(uuid.uuid4()),
                user_id=user_id,
                name=name,
                file_path=file_path,
                row_count=row_count,
                columns=columns_list,
                created_at=datetime.now(timezone.utc),
            )
            session.add(record)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.warning(f"[DATASET RECORD DB ERROR]: {e}")
        finally:
            session.close()

        logger.info(f"[LOAD CSV SUCCESS] Dataset '{name}' loaded with {row_count} rows, {len(columns_list)} columns.")

        return {
            "status": "success",
            "dataset_name": name,
            "row_count": row_count,
            "column_count": len(columns_list),
            "columns": columns_list,
            "data_types": dtypes_dict,
            "preview": preview_records,
        }
    except Exception as e:
        logger.error(f"[LOAD CSV ERROR]: {e}")
        return {"status": "error", "message": str(e)}


def analyze_business_dataset(
    dataset_name_or_path: str,
    metric_column: str,
    group_by_column: Optional[str] = None,
    aggregation: str = "mean",
) -> Dict:
    """Calculates quantitative business metrics and group-by aggregations (e.g. highest average sales product).

    Args:
        dataset_name_or_path: Name or file path of the loaded dataset.
        metric_column: Column name to compute values on (e.g. 'sales', 'revenue', 'price').
        group_by_column: Optional column to group by (e.g. 'product', 'category', 'region').
        aggregation: Aggregation function ('mean', 'sum', 'count', 'min', 'max', default 'mean').
    """
    df = _get_or_load_df(dataset_name_or_path)
    if df is None:
        return {
            "status": "error",
            "message": f"Dataset '{dataset_name_or_path}' not found. Please load CSV first.",
        }

    # Case-insensitive column matching helper
    cols_map = {c.lower(): c for c in df.columns}
    actual_metric = cols_map.get(metric_column.lower())
    if not actual_metric:
        return {
            "status": "error",
            "message": f"Metric column '{metric_column}' not found in dataset columns: {list(df.columns)}",
        }

    agg = aggregation.lower()

    try:
        # 1. Group-by aggregation
        if group_by_column:
            actual_group = cols_map.get(group_by_column.lower())
            if not actual_group:
                return {
                    "status": "error",
                    "message": f"Group-by column '{group_by_column}' not found in dataset.",
                }

            grouped = df.groupby(actual_group)[actual_metric].agg(agg).reset_index()
            grouped = grouped.sort_values(by=actual_metric, ascending=False)
            top_ranked = grouped.iloc[0].to_dict()
            lowest_ranked = grouped.iloc[-1].to_dict()

            results_list = grouped.to_dict(orient="records")

            return {
                "status": "success",
                "dataset": dataset_name_or_path,
                "metric": actual_metric,
                "group_by": actual_group,
                "aggregation": agg,
                "top_ranked": {
                    "group": top_ranked[actual_group],
                    "value": float(top_ranked[actual_metric]),
                },
                "lowest_ranked": {
                    "group": lowest_ranked[actual_group],
                    "value": float(lowest_ranked[actual_metric]),
                },
                "results": results_list,
                "summary": (
                    f"🏆 The {actual_group} with the highest {agg} {actual_metric} is "
                    f"<b>{top_ranked[actual_group]}</b> with <b>{float(top_ranked[actual_metric]):,.2f}</b>."
                ),
            }

        # 2. Overall dataset metrics
        series = df[actual_metric]
        total = float(series.sum())
        mean_val = float(series.mean())
        max_val = float(series.max())
        min_val = float(series.min())

        return {
            "status": "success",
            "dataset": dataset_name_or_path,
            "metric": actual_metric,
            "total": total,
            "mean": mean_val,
            "max": max_val,
            "min": min_val,
            "count": len(series),
            "summary": (
                f"📊 <b>{actual_metric.title()} Overview:</b>\n"
                f"• Total: {total:,.2f}\n"
                f"• Mean / Average: {mean_val:,.2f}\n"
                f"• Max: {max_val:,.2f} | Min: {min_val:,.2f}"
            ),
        }
    except Exception as e:
        logger.error(f"[ANALYZE DATASET ERROR]: {e}")
        return {"status": "error", "message": str(e)}


def run_safe_data_query(
    query_expression: str,
    dataset_name_or_path: Optional[str] = None,
) -> Dict:
    """Executes a safe pandas query / filter expression on the loaded dataset.

    Args:
        query_expression: Safe boolean query filter (e.g. 'sales > 500' or 'region == "West"').
        dataset_name_or_path: Dataset name or path (defaults to active dataset).
    """
    target = dataset_name_or_path or (next(iter(_ACTIVE_DATASETS.keys())) if _ACTIVE_DATASETS else None)
    if not target:
        return {"status": "error", "message": "No active dataset loaded. Please load CSV first."}

    df = _get_or_load_df(target)
    if df is None:
        return {"status": "error", "message": f"Dataset '{target}' not found."}

    try:
        # Safe pandas query without Python eval vulnerabilities
        filtered_df = df.query(query_expression)
        return {
            "status": "success",
            "query": query_expression,
            "matching_rows": len(filtered_df),
            "total_rows": len(df),
            "results_preview": filtered_df.head(5).to_dict(orient="records"),
        }
    except Exception as e:
        logger.error(f"[SAFE QUERY ERROR]: {e}")
        return {"status": "error", "message": str(e)}


def save_business_report(
    title: str,
    query: str,
    summary: str,
    metrics: Optional[Dict[str, Any]] = None,
    user_id: str = "default",
) -> Dict:
    """Persists a structured business intelligence report to the database.

    Args:
        title: Title of the business report.
        query: Original analytical question asked.
        summary: Executive analysis and findings.
        metrics: Dictionary of key quantitative metrics.
        user_id: User identifier.
    """
    session = SessionLocal()
    try:
        report = BusinessReport(
            id=str(uuid.uuid4()),
            user_id=user_id,
            title=title.strip(),
            query=query.strip(),
            summary=summary.strip(),
            metrics=metrics or {},
            created_at=datetime.now(timezone.utc),
        )
        session.add(report)
        session.commit()
        logger.info(f"[BUSINESS REPORT SAVED] id={report.id} title='{report.title}'")

        return {
            "status": "success",
            "message": f"Business report '{report.title}' saved successfully.",
            "report": {
                "id": report.id,
                "title": report.title,
                "created_at": report.created_at.isoformat(),
            },
        }
    except Exception as e:
        session.rollback()
        logger.error(f"[SAVE BUSINESS REPORT ERROR]: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        session.close()


def list_business_reports(user_id: str = "default") -> Dict:
    """Lists saved business intelligence reports.

    Args:
        user_id: User identifier.
    """
    session = SessionLocal()
    try:
        reports = (
            session.query(BusinessReport)
            .filter(BusinessReport.user_id == user_id)
            .order_by(BusinessReport.created_at.desc())
            .all()
        )
        formatted = []
        for r in reports:
            formatted.append({
                "id": r.id,
                "title": r.title,
                "query": r.query,
                "summary_preview": r.summary[:200] + "..." if len(r.summary) > 200 else r.summary,
                "metrics": r.metrics or {},
                "created_at": r.created_at.isoformat() if r.created_at else "",
            })

        return {
            "status": "success",
            "count": len(formatted),
            "reports": formatted,
        }
    except Exception as e:
        logger.error(f"[LIST BUSINESS REPORTS ERROR]: {e}")
        return {"status": "error", "message": str(e), "reports": []}
    finally:
        session.close()
