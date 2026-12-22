"""Policy arithmetic over explicitly cited claims, not automatic fact extraction."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
from .validation import ConsistencyError,check_citation


def number(value):
    try:
        result=Decimal(value)
        if not result.is_finite():raise InvalidOperation()
        return result
    except (InvalidOperation,ValueError):raise ConsistencyError('Commercial values must be finite decimal numbers.') from None


def verify_pricing(years,prepared,*,accepting=False):
    if len({y.period for y in years})!=len(years):raise ConsistencyError('Duplicate financial assessment periods.')
    for y in years:
        for c in y.evidence:check_citation(c,prepared)
        if not y.evidence:raise ConsistencyError('Financial claims need source citations.')
        price,discount,net=map(number,(y.list_price,y.discount_percent,y.net_charge))
        if price<=0 or net<=0 or not 0<=discount<=20:raise ConsistencyError('No supported price route for these financial terms.')
        if (price*(1-discount/100)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)!=net:
            raise ConsistencyError('Net charges do not match the total discount and rounding rule.')
        if y.direct_cost is not None:
            cost=number(y.direct_cost)
            if cost<0:raise ConsistencyError('Recurring cost cannot be negative.')
            if discount>10 and (net-cost)/net*100<65 and accepting:
                raise ConsistencyError('A failing committed year cannot support fallback acceptance, regardless of average margin.')
        elif discount>10 and accepting:raise ConsistencyError('Fallback acceptance requires year-specific recurring cost evidence.')
        # Source citations and arithmetic are checked independently. Counter terms
        # are proposals; the source need not already contain the proposed price.
        if accepting:
            text=' '.join(c.quote or '' for c in y.evidence)
            values=re.findall(r'(?<![\w.])\d[\d,]*(?:\.\d+)?',text)
            available={number(v.replace(',','')) for v in values}
            for v in (price,discount,net):
                if v not in available:raise ConsistencyError('Accepted financial value is not present in the cited text.')
            if y.direct_cost is not None and number(y.direct_cost) not in available:
                raise ConsistencyError('Accepted cost is not present in cited text.')
