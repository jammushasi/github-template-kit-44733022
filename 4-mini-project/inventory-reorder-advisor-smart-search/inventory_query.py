"""Validated inventory query plans: the model selects fields, pandas supplies facts."""
import pandas as pd


def execute_query(df, plan):
    cols = list(df.columns)
    if not isinstance(plan, dict):
        raise ValueError('Invalid query plan')
    if plan.get('unsupported'):
        raise ValueError('Question is outside the inventory dataset or is unclear.')
    out = df.copy()
    for f in plan.get('filters', []):
        col, op, val = f['column'], f['operator'], f['value']
        if col not in cols:
            raise ValueError('Unknown filter field')
        s = out[col]
        if pd.api.types.is_numeric_dtype(s):
            v = float(val)
            ops = {'eq': s.eq, 'gt': s.gt, 'gte': s.ge, 'lt': s.lt, 'lte': s.le, 'ne': s.ne}
            if op not in ops: raise ValueError('Invalid numeric operator')
            mask = ops[op](v)
        else:
            s = s.astype(str).str.casefold()
            v = str(val).casefold()
            if op == 'contains': mask = s.str.contains(v, regex=False)
            elif op == 'eq': mask = s.eq(v)
            elif op == 'ne': mask = s.ne(v)
            else: raise ValueError('Invalid text operator')
        out = out[mask]
    agg = plan.get('aggregate') or 'none'
    field = plan.get('aggregate_column')
    group = plan.get('group_by')
    if agg != 'none':
        if agg not in ('count','sum','mean','min','max') or (group and group not in cols):
            raise ValueError('Invalid aggregate')
        if agg != 'count' and (field not in cols or not pd.api.types.is_numeric_dtype(df[field])):
            raise ValueError('Aggregation needs a numeric field')
        if out.empty:
            return pd.DataFrame()
        if group:
            g = out.groupby(group, dropna=False)
            out = (g.size() if agg == 'count' else g[field].agg(agg)).reset_index(name=agg)
        else:
            return pd.DataFrame({agg: [len(out) if agg == 'count' else out[field].agg(agg)]})
    sort = plan.get('sort_by')
    if sort:
        if sort not in out.columns: raise ValueError('Unknown sort field')
        out = out.sort_values(sort, ascending=not bool(plan.get('descending')), na_position='last')
    limit = plan.get('limit')
    if limit is not None:
        out = out.head(max(1, min(int(limit), 10000)))
    fields = plan.get('columns') or list(out.columns)
    if agg != 'none': fields = list(out.columns)
    if not isinstance(fields, list) or any(c not in out.columns for c in fields):
        raise ValueError('Unknown output field')
    return out[fields].reset_index(drop=True)


def smart_search(df, question, field='All fields', ai_plan=None):
    """Handle common numeric sentences locally, then use AI for complex queries."""
    import re
    from reorder_logic import search_rows
    q = question.strip().casefold()
    if not q:
        return df.copy()
    aliases = {'stock_on_hand': ['stock on hand', 'stock_on_hand', 'available stock', 'stock', 'stocks'], 'avg_daily_sales': ['avg_daily_sales', 'average daily sales', 'daily sales'], 'lead_time_days': ['lead_time_days', 'lead time'], 'unit_cost': ['unit_cost', 'unit cost', 'price'], 'days_of_stock_left': ['days_of_stock_left', 'days of stock left'], 'reorder_qty': ['reorder_qty', 'reorder quantity'], 'line_cost': ['line_cost', 'line cost']}
    matches = [(len(a), c) for c, aa in aliases.items() if c in df for a in aa if re.search(r'(?<!\w)'+re.escape(a)+r'(?!\w)', q)]
    col = max(matches)[1] if matches else field
    number = r'-?\d+(?:\.\d+)?'
    if col in df and pd.api.types.is_numeric_dtype(df[col]) and not re.search(r'\b(only|highest|lowest|top|total|average of|count|or)\b', q):
        # Reject multi-field conditions; let AI handle those.
        other = {c for _, c in matches if c != col and not (c == 'stock_on_hand' and col == 'days_of_stock_left')}
        if not other and not re.search(r'\b(and|with)\b.*\b(urgency|supplier|sku|product_name)\b', q):
            between = re.search(r'\bbetween\s+('+number+r')\s+and\s+('+number+r')', q)
            nums = re.findall(number, q)
            if between and len(nums)==2:
                lo, hi = map(float, between.groups())
                return df[df[col].between(lo, hi)].copy()
            if len(nums)==1:
                v = float(nums[0]); s = df[col]
                if re.search(r'at least|greater than or equal|>=', q): mask=s.ge(v)
                elif re.search(r'at most|less than or equal|<=', q): mask=s.le(v)
                elif re.search(r'greater than|more than|above|over|>', q): mask=s.gt(v)
                elif re.search(r'less than|below|under|<', q): mask=s.lt(v)
                else: mask=s.eq(v)
                return df[mask].copy()
    literal = search_rows(df, question, field)
    if not literal.empty or not re.search(r'\b(show|give|find|list|which|what|how|products|with|between|above|below)\b', q):
        return literal
    if ai_plan is None:
        raise ValueError('Complex question: configure GROQ_API_KEY to use OpenAI, or enter a simple field and value.')
    return execute_query(df, ai_plan(question))
