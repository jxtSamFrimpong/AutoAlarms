# Phase 2: Hardening Plan

## Priority 1: CloudWatch Metric Math Limit Handling (33 expressions max)

### Issue

CloudWatch Metric Math has a hard limit of 33 metric expressions per widget. The percentage widgets (storage, memory, connections, transaction log) each add one expression per RDS instance. Exceeding this limit will cause dashboard creation to fail.

### Test Scenario

- With 30 instances: OK (30 < 33)
- With 34 instances: FAIL (34 > 33) - dashboard update will throw error

### Solution Strategy

1. **Add instance count validation** in `dashboard.py:build_dashboard()` before building widgets
2. **Log warning** when approaching limit (e.g., > 25 instances)
3. **Document limitation** in README
4. **Future**: If needed, implement widget pagination (split one metric across multiple widgets)

### Files to Modify

- `dashboard.py`: Add `MAX_INSTANCES_PER_WIDGET = 33` constant and validation
- `config.py`: Add `MAX_INSTANCES_PER_WIDGET` constant
- `src/requirements.txt` or README: Document the limitation

---

## Priority 2: Period Consistency Audit

### Current State

All widgets currently use `period: 300` (5 minutes). This is consistent but should be:

1. Verified as intentional
2. Made configurable via environment variable
3. Documented in handler and config

### Solution

1. Add `METRIC_PERIOD` config variable (default 300)
2. Update all widget creation functions to use `METRIC_PERIOD` from config
3. Add unit test to verify period consistency across all widget types

### Files to Modify

- `config.py`: Add `METRIC_PERIOD` environment variable (default 300)
- `widgets.py`: Replace hardcoded `'period': 300` with `'period': METRIC_PERIOD`
- `tests/unit/test_widgets.py`: Add period consistency test

---

## Priority 3: Refactor widgets.py (currently 330 lines → target ~100 lines per file)

### Current Structure

`widgets.py` contains 5 functions:

- `create_metric_widget()` - Generic metric widget (50 lines)
- `create_storage_percentage_widget()` - Storage % widget (60 lines)
- `create_memory_percentage_widget()` - Memory % widget (60 lines)
- `create_connection_percentage_widget()` - Connection % widget (60 lines)
- `create_transaction_log_widget()` - Transaction log widget (60 lines)

### Target Structure

Split into three focused modules:

```
widgets/
  __init__.py          # Export public functions
  metric.py            # Generic metric widget (~50 lines)
  percentage.py        # Storage %, Memory %, Connection % (~100 lines)
  transaction_logs.py  # Engine-aware transaction log widget (~60 lines)
```

### Files to Create

- `src/widgets/__init__.py`: Export all widget builders
- `src/widgets/metric.py`: Generic metric widget builder
- `src/widgets/percentage.py`: Percentage-based widgets (storage, memory, connections)
- `src/widgets/transaction_logs.py`: Engine-aware transaction log widget

### Files to Remove

- `src/widgets.py` (replace with package)

### Files to Update

- `src/dashboard.py`: Update imports from `from widgets import (...)` to match new structure
- Tests: Update imports to match new module structure

---

## Priority 4: MicroBurst Metrics (Future Consideration)

### Context

OpenSearch Phase 1 includes MicroBurst monitoring for EBS volume burst credits. RDS also has burst capacity for EBS-backed storage (particularly gp2 and gp3 volumes).

### Scope Decision

Currently OUT OF SCOPE for Phase 2. Reason: RDS doesn't directly expose burst metrics in CloudWatch. Burst balance is available only for gp2 volumes and requires:

- `BurstBalance` metric (only available if storage_type='gp2')
- Conditional widget creation based on storage type

### If Included Later

```python
def create_micro_burst_widget(instance_configs):
    """Show BurstBalance % for gp2 instances."""
    # Separate gp2 instances
    gp2_configs = [c for c in instance_configs if c.get('storage_type') == 'gp2']
    if not gp2_configs:
        return None  # No gp2 instances
    # Create widget for BurstBalance metric
```

---

## Priority 5: Performance Considerations

### Analysis Needed

1. **Dashboard JSON size**: With 34 instances × 14 metrics = 476 metric series. CloudWatch dashboard limit is ~100KB. Check if we're within bounds.
2. **Lambda execution time**: Current implementation makes 2 main RDS API calls (list_instances, describe_DBInstances × N). Check if execution time is acceptable.
3. **CloudWatch API calls**: Each dashboard update = 1 put_dashboard call. Acceptable.
4. **Cost implications**: Negligible (dashboard storage + API calls are minimal).

### Testing

- Add performance test that measures:
  - Dashboard JSON size (should be < 100KB with 50 instances)
  - Handler execution time (should be < 30 sec for 50 instances)
  - Number of boto3 API calls

---

## Implementation Order

1. **Priority 1 (Critical)**: Instance count validation → Prevents production failures
2. **Priority 2 (Important)**: Period consistency → Improves flexibility
3. **Priority 3 (Important)**: Refactor widgets.py → Maintains code quality standards
4. **Priority 5 (Informational)**: Performance analysis → Validates scalability
5. **Priority 4 (Future)**: MicroBurst → Deferred for now

---

## Test Coverage Changes

### New Tests Needed

- `test_widget_limit_validation`: Verify >= 33 instances triggers warning/error
- `test_period_consistency`: Verify all widgets use same period value
- `test_performance_*`: Dashboard size, execution time, API calls

### Modified Tests

- Widget imports updated to match new package structure
- Dashboard build tests updated if validation logic is added

---

## Risk Assessment

| Phase | Risk                         | Mitigation                                    |
| ----- | ---------------------------- | --------------------------------------------- |
| 1     | Will fail on >33 instances   | Add validation + log warning                  |
| 2     | Period config change         | Backward compatible (default 300)             |
| 3     | Refactoring breaks imports   | Update all imports systematically + run tests |
| 5     | Performance issue discovered | Document limitation or optimize               |
