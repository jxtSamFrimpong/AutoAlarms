locals {
  # What to listen for in every region. The function decides what each event means.
  patterns = {
    rds = {
      source      = ["aws.rds"]
      detail-type = ["RDS DB Instance Event", "RDS DB Cluster Event"]
      detail = { EventID = [
        "RDS-EVENT-0003", # instance deleted
        "RDS-EVENT-0005", # instance created
        "RDS-EVENT-0014", # instance class changed
        "RDS-EVENT-0017", # storage changed
        "RDS-EVENT-0092", # parameter group changed
        "RDS-EVENT-0170", # cluster created
        "RDS-EVENT-0171", # cluster deleted
        "RDS-EVENT-0218", # storage changed by autoscaling
      ] }
    }
    msk = {
      source      = ["aws.kafka", "aws.kafka-cluster"]
      detail-type = ["AWS API Call via CloudTrail"]
      detail = { eventName = [
        "CreateCluster", "CreateClusterV2", "DeleteCluster",
        "UpdateBrokerCount", "UpdateBrokerType", "UpdateMonitoring", "UpdateSecurity",
        "TagResource", "UntagResource",
      ] }
    }
    elasticache = {
      source      = ["aws.elasticache"]
      detail-type = ["AWS API Call via CloudTrail"]
      detail = { eventName = [
        "CreateCacheCluster", "DeleteCacheCluster", "ModifyCacheCluster",
        "CreateReplicationGroup", "DeleteReplicationGroup", "ModifyReplicationGroup",
        "ModifyReplicationGroupShardConfiguration", "IncreaseReplicaCount", "DecreaseReplicaCount",
        "CreateServerlessCache", "DeleteServerlessCache", "ModifyServerlessCache",
        "AddTagsToResource", "RemoveTagsFromResource",
      ] }
    }
    elasticache-news = {
      source      = ["aws.elasticache"]
      detail-type = ["Cache Created", "Cache Updated", "Cache Deleted"]
    }
    opensearch = {
      source      = ["aws.es"]
      detail-type = ["AWS API Call via CloudTrail"]
      detail = { eventName = [
        "CreateDomain", "DeleteDomain", "UpdateDomainConfig", "UpgradeDomain",
        "CreateElasticsearchDomain", "DeleteElasticsearchDomain",
        "UpdateElasticsearchDomainConfig", "UpgradeElasticsearchDomain",
        "AddTags", "RemoveTags",
      ] }
    }
    opensearch-news = {
      source      = ["aws.es"]
      detail-type = ["Amazon OpenSearch Service Domain Update Notification"]
    }
    ec2-instances = {
      source      = ["aws.ec2"]
      detail-type = ["EC2 Instance State-change Notification"]
      detail      = { state = ["running", "shutting-down", "terminated"] }
    }
    ec2-groups = {
      source      = ["aws.autoscaling"]
      detail-type = ["AWS API Call via CloudTrail"]
      detail = { eventName = [
        "CreateAutoScalingGroup", "UpdateAutoScalingGroup", "DeleteAutoScalingGroup",
        "EnableMetricsCollection", "DisableMetricsCollection",
        "CreateOrUpdateTags", "DeleteTags",
      ] }
    }
    # Not by ARN as below: that would include every disk, snapshot and network interface.
    ec2-tags = {
      source = ["aws.tag"]
      detail = { service = ["ec2"], resource-type = ["instance"] }
    }
    tags = {
      source = ["aws.tag"]
      resources = [
        { prefix = "arn:${local.partition}:elasticache:" },
        { prefix = "arn:${local.partition}:es:" },
        { prefix = "arn:${local.partition}:kafka:" },
        { prefix = "arn:${local.partition}:rds:" },
      ]
    }
    rds-tags-cloudtrail = {
      source      = ["aws.rds"]
      detail-type = ["AWS API Call via CloudTrail"]
      detail      = { eventName = ["AddTagsToResource", "RemoveTagsFromResource"] }
    }
    alarms = {
      source      = ["aws.cloudwatch"]
      detail-type = ["CloudWatch Alarm State Change"]
      detail      = { alarmName = [{ prefix = "${local.alarm_prefix}/" }] }
    }
  }

  home_rules = merge(
    { for name, pattern in local.patterns : name => { pattern = jsonencode(pattern), schedule = null } },
    {
      config = {
        schedule = null
        pattern = jsonencode({
          source      = ["aws.s3"]
          detail-type = ["Object Created", "Object Deleted"]
          detail      = { bucket = { name = [aws_s3_bucket.config.id] } }
        })
      }
      refresh = { pattern = null, schedule = local.schedule }
    },
  )

  forwards = {
    for pair in setproduct(local.other_regions, keys(local.patterns)) :
    "${pair[0]}/${pair[1]}" => { region = pair[0], name = pair[1] }
  }
}

# --- Home region: straight to the queue ------------------------------------------------------

resource "aws_cloudwatch_event_rule" "home" {
  for_each = local.home_rules

  name                = "${var.name}-${each.key}"
  description         = "Sends work to AutoAlarms."
  event_pattern       = each.value.pattern
  schedule_expression = each.value.schedule
  tags                = var.tags
}

resource "aws_cloudwatch_event_target" "queue" {
  for_each = aws_cloudwatch_event_rule.home

  rule = each.value.name
  arn  = aws_sqs_queue.queue.arn
}

# --- Other regions: forward to the home region, whose rules above then match -----------------

resource "aws_cloudwatch_event_rule" "forward" {
  for_each = local.forwards

  region        = each.value.region
  name          = "${var.name}-${each.value.name}"
  description   = "Forwards events to AutoAlarms in ${local.home}."
  event_pattern = jsonencode(local.patterns[each.value.name])
  tags          = var.tags
}

resource "aws_cloudwatch_event_target" "forward" {
  for_each = local.forwards

  region   = each.value.region
  rule     = aws_cloudwatch_event_rule.forward[each.key].name
  arn      = local.home_bus
  role_arn = aws_iam_role.forward[0].arn
}
