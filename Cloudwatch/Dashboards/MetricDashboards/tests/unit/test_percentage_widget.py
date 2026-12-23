"""Tests for create_percentage_widget function (TDD - tests written before implementation)."""

import pytest
from widgets import create_percentage_widget


def test_percentage_widget_normal_case(sample_domain_configs):
    """Test percentage widget with multiple domains."""
    numerator_metric = "ThreadpoolSearchRejected"
    denominator_metric = "ThreadpoolSearchThreads"

    widget = create_percentage_widget(
        title="Thread Search Used %",
        numerator_metric=numerator_metric,
        denominator_metric=denominator_metric,
        domain_configs=sample_domain_configs,
        period=60
    )

    # Verify widget structure
    assert widget['type'] == 'metric'
    assert widget['properties']['title'] == 'Thread Search Used %'
    assert widget['properties']['period'] == 60
    assert widget['properties']['view'] == 'timeSeries'

    # Verify y-axis is percentage (0-100)
    assert widget['properties']['yAxis']['left']['min'] == 0
    assert widget['properties']['yAxis']['left']['max'] == 100

    # Verify we have metrics for both domains
    metrics = widget['properties']['metrics']
    assert len(metrics) > 0

    # Verify metric math expression exists for percentage calculation
    expression_metrics = [m for m in metrics if isinstance(m, list) and len(m) == 1 and 'expression' in m[0]]
    assert len(expression_metrics) == 2  # One per domain


def test_percentage_widget_zero_denominator_handling(sample_domain_config):
    """Test that zero denominator uses CloudWatch IF() to return 0, not crash."""
    widget = create_percentage_widget(
        title="Test Widget",
        numerator_metric="SomeNumerator",
        denominator_metric="SomeDenominator",
        domain_configs=[sample_domain_config],
        period=60
    )

    # Find the expression metric
    metrics = widget['properties']['metrics']
    expression_metrics = [m for m in metrics if isinstance(m, list) and len(m) == 1 and 'expression' in m[0]]

    assert len(expression_metrics) == 1
    expression = expression_metrics[0][0]['expression']

    # Verify IF() function is used to handle division by zero
    assert 'IF(' in expression.upper() or 'if(' in expression
    # Expression should check denominator and return 0 if zero
    # Example: IF(denominator == 0, 0, (numerator / denominator) * 100)


def test_percentage_widget_empty_domain_list():
    """Test percentage widget with empty domain list."""
    widget = create_percentage_widget(
        title="Empty Test",
        numerator_metric="SomeMetric",
        denominator_metric="AnotherMetric",
        domain_configs=[],
        period=60
    )

    # Should return valid widget structure, but with no metrics
    assert widget['type'] == 'metric'
    assert widget['properties']['title'] == 'Empty Test'

    # Metrics list should be empty or contain only text widget
    metrics = widget['properties']['metrics']
    assert len(metrics) == 0


def test_percentage_widget_single_domain(sample_domain_config):
    """Test percentage widget with single domain."""
    widget = create_percentage_widget(
        title="Single Domain Test",
        numerator_metric="CPUUtilization",
        denominator_metric="MaxCPU",
        domain_configs=[sample_domain_config],
        period=300
    )

    assert widget['type'] == 'metric'
    assert widget['properties']['period'] == 300

    # Should have one expression metric for the single domain
    metrics = widget['properties']['metrics']
    expression_metrics = [m for m in metrics if isinstance(m, list) and len(m) == 1 and 'expression' in m[0]]
    assert len(expression_metrics) == 1

    # Verify domain name is in label
    label = expression_metrics[0][0]['label']
    assert label == 'test-domain'


def test_percentage_widget_cloudwatch_limit_edge_case():
    """
    Test that widget handles large domain count gracefully.

    Phase 1: Widget should not crash with many domains.
    Phase 2 (TODO): Will add truncation or splitting when domain count > 33.

    CloudWatch Metric Math limit: ~100 metrics per expression.
    With 2 metrics per domain (numerator + denominator), limit is ~33 domains.
    """
    # Create 40 mock domain configs to exceed the limit
    many_domains = [
        {
            'domain_name': f'domain-{i}',
            'volume_size_gb': 100,
            'instance_count': 3,
            'total_storage_mb': 100 * 3 * 1024,
            'instance_type': 'r6g.large.search'
        }
        for i in range(40)
    ]

    # Phase 1: Just verify it doesn't crash and returns valid widget
    widget = create_percentage_widget(
        title="Large Scale Test",
        numerator_metric="SomeMetric",
        denominator_metric="AnotherMetric",
        domain_configs=many_domains,
        period=60
    )

    # Should return valid widget structure
    assert widget['type'] == 'metric'
    assert widget['properties']['title'] == 'Large Scale Test'

    # Verify all 40 domains are included (Phase 2 will handle truncation)
    metrics = widget['properties']['metrics']
    expression_metrics = [m for m in metrics if isinstance(m, list) and len(m) == 1 and 'expression' in m[0]]
    assert len(expression_metrics) == 40  # Phase 2 will truncate to 33


def test_percentage_widget_default_period(sample_domain_config):
    """Test that default period is 60 seconds if not specified."""
    widget = create_percentage_widget(
        title="Default Period Test",
        numerator_metric="TestMetric",
        denominator_metric="TestDenominator",
        domain_configs=[sample_domain_config]
        # No period specified
    )

    # Should default to 60 seconds (1 minute)
    assert widget['properties']['period'] == 60
