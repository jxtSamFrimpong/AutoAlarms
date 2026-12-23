import json
from abc import ABC, abstractmethod
from urllib import request, error

class Notifier(ABC):
    """
    Abstract base class for all notification platforms.
    """
    def __init__(self, webhook_url):
        self.webhook_url = webhook_url

    @abstractmethod
    def _create_message_payload(self, alarm_info):
        """
        Creates the platform-specific message payload.
        """
        pass

    def send_notification(self, alarm_info):
        """
        Sends the message to the specified webhook URL.
        """
        payload = self._create_message_payload(alarm_info)
        data = json.dumps(payload).encode('utf-8')
        
        req = request.Request(self.webhook_url, data=data, headers={'Content-Type': 'application/json'})
        
        try:
            with request.urlopen(req) as res:
                response_body = res.read().decode('utf-8')
                print(f"Response from Teams: {response_body}")
        except error.HTTPError as e:
            print(f"Error sending notification: {e.code} - {e.reason}")
            raise e
        except error.URLError as e:
            print(f"URL Error: {e.reason}")
            raise e
        except Exception as e:
            print(f"An unexpected error occurred: {e}")
            raise e


class TeamsNotifier(Notifier):
    """
    Notifier for Microsoft Teams, using Adaptive Cards.
    """
    def _create_message_payload(self, alarm_info):
        """
        Creates the Adaptive Card JSON for a Teams message.
        """
        event_name = alarm_info.get('event_name', 'Unknown')
        alarm_name = alarm_info.get('alarm_name', 'Unknown')
        aws_account = alarm_info.get('aws_account', 'Unknown')
        aws_region = alarm_info.get('aws_region', 'Unknown')
        
        status = "Created" if event_name == "PutMetricAlarm" else "Deleted"
        title = f"AWS Alarm {status}: {alarm_name}"
        color = "153, 204, 0" if status == "Created" else "204, 0, 0"

        return {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": None,
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.2",
                        "body": [
                            {
                                "type": "ColumnSet",
                                "columns": [
                                    {
                                        "type": "Column",
                                        "width": "stretch",
                                        "items": [
                                            {
                                                "type": "TextBlock",
                                                "size": "Medium",
                                                "weight": "Bolder",
                                                "text": title,
                                                "wrap": True,
                                            }
                                        ]
                                    }
                                ]
                            },
                            {
                                "type": "FactSet",
                                "facts": [
                                    {
                                        "title": "Alarm Name:",
                                        "value": alarm_name
                                    },
                                    {
                                        "title": "Status:",
                                        "value": status
                                    },
                                    {
                                        "title": "AWS Account:",
                                        "value": aws_account
                                    },
                                    {
                                        "title": "Region:",
                                        "value": aws_region
                                    }
                                ]
                            }
                        ],
                        "msteams": {
                            "width": "Full",
                            "themeColor": color
                        }
                    }
                }
            ]
        }