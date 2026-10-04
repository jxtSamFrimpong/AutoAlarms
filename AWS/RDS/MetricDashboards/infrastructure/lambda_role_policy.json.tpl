{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DiscoverRDSInstances",
      "Effect": "Allow",
      "Action": [
        "rds:DescribeDBInstances"
      ],
      "Resource": "*"
    },
    {
      "Sid": "ManageDashboard",
      "Effect": "Allow",
      "Action": [
        "cloudwatch:PutDashboard"
      ],
      "Resource": "arn:aws:cloudwatch::${account_id}:dashboard/${dashboard_name}"
    },
    {
      "Sid": "CloudWatchLogsForLambda",
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:${region}:${account_id}:log-group:/aws/lambda/${function_name}:*"
    }
  ]
}
