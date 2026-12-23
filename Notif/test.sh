curl --location '' \
--header 'Content-Type: application/json' \
--data '{
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": null,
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
                                                "text": "title",
                                                "wrap": "true",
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
                                        "value": "alarm_name"
                                    },
                                    {
                                        "title": "Status:",
                                        "value": "status"
                                    },
                                    {
                                        "title": "AWS Account:",
                                        "value": "aws_account"
                                    },
                                    {
                                        "title": "Region:",
                                        "value": "aws_region"
                                    }
                                ]
                            }
                        ],
                        "msteams": {
                            "width": "Full",
                            "themeColor": "color"
                        }
                    }
                }
            ]
        }'