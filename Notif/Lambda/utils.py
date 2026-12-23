import json

def parse_event(event):
    """
    Parses the EventBridge event to extract relevant alarm information.
    """
    detail = event.get('detail', {})
    request_parameters = detail.get('requestParameters', {})
    event_name = detail.get('eventName')
    aws_account = event.get('account', None)
    aws_region = detail.get('awsRegion')
    user_agent = detail.get('userAgent', None)

    if event_name == 'PutMetricAlarm':
        # For alarm creation, the name is in AlarmName
        alarm_name = request_parameters.get('alarmName')
    elif event_name == 'DeleteAlarms':
        # For alarm deletion, it's in the Alarms list
        alarm_names = request_parameters.get('alarmNames', [])
        alarm_name = alarm_names[0] if alarm_names else "Unknown"
    else:
        # Not a relevant event
        return None

    return {
        "event_name": event_name,
        "alarm_name": alarm_name,
        "aws_account": aws_account,
        "aws_region": aws_region,
        "user_agent": user_agent
    }