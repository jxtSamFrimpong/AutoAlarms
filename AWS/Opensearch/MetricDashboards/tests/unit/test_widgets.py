from widgets import create_storage_percentage_widget, create_metric_widget


def test_storage_widget_structure():
    widget = create_storage_percentage_widget('my-domain', 307200, 0, 0)

    assert widget['type'] == 'metric'
    assert widget['x'] == 0
    assert widget['y'] == 0
    assert widget['width'] == 12
    assert widget['height'] == 6


def test_storage_widget_metric_math():
    widget = create_storage_percentage_widget('my-domain', 307200, 0, 0)
    expression = widget['properties']['metrics'][0][0]['expression']

    assert '307200' in expression
    assert expression == '100 - (m1 / 307200 * 100)'


def test_storage_widget_thresholds():
    widget = create_storage_percentage_widget('my-domain', 307200, 0, 0)
    annotations = widget['properties']['annotations']['horizontal']

    values = {a['value'] for a in annotations}
    assert 75 in values  # 25% free = warning
    assert 85 in values  # 15% free = critical


def test_storage_widget_y_axis():
    widget = create_storage_percentage_widget('my-domain', 307200, 0, 0)
    y_axis = widget['properties']['yAxis']['left']

    assert y_axis['min'] == 0
    assert y_axis['max'] == 100


def test_metric_widget_basic():
    widget = create_metric_widget('CPU', 'CPUUtilization', 'my-domain', 0, 0, 6)

    assert widget['type'] == 'metric'
    assert widget['width'] == 6
    assert widget['properties']['stat'] == 'Average'
    assert 'yAxis' not in widget['properties']


def test_metric_widget_with_y_axis():
    widget = create_metric_widget('CPU', 'CPUUtilization', 'my-domain', 0, 0, 6, y_axis_max=100)

    assert widget['properties']['yAxis']['left']['max'] == 100
    assert widget['properties']['yAxis']['left']['min'] == 0


def test_metric_widget_custom_stat():
    widget = create_metric_widget('JVM', 'JVMMemoryPressure', 'my-domain', 6, 0, 6, stat='Maximum')

    assert widget['properties']['stat'] == 'Maximum'
