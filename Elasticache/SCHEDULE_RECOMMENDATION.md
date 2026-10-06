# ElastiCache Alarm Refresh Schedule Recommendation

## Current Issue
The refresh schedule is currently set to run every 5 minutes:
```terraform
schedule_expression = "cron(*/5 * * * ? *)"
```

This causes:
- CloudWatch API throttling due to high frequency
- Unnecessary Lambda executions (clusters don't change every 5 minutes)
- Higher costs
- API rate limit exhaustion

## Recommended Schedules

### Option 1: Hourly (Recommended)
```terraform
schedule_expression = "cron(0 * * * ? *)"  # Every hour at minute 0
```
**Benefits:** 
- Reasonable balance between responsiveness and resource usage
- Catches missed alarms within 1 hour
- Reduces API calls by 12x (from every 5 min to every hour)

### Option 2: Every 6 Hours
```terraform
schedule_expression = "cron(0 */6 * * ? *)"  # Every 6 hours
```
**Benefits:**
- Very light on resources
- Still catches issues within reasonable time
- Reduces API calls by 72x

### Option 3: Daily (Original Design)
```terraform
schedule_expression = "cron(0 0 ? * MON *)"  # Every Monday at midnight UTC
```
**Benefits:**
- Minimal resource usage
- Original intended design
- Weekly maintenance window approach

## Why This Matters

### With Smart Retry System
Now that we have the smart retry mechanism that:
- Automatically retries failed alarm creation every 3 minutes (up to 5 times)
- Creates alarms as soon as clusters become available
- Only falls back to refresh after max retries

The refresh schedule can be much less aggressive since:
1. **Primary alarm creation** happens immediately on cluster creation
2. **Retry mechanism** handles transient failures automatically  
3. **Refresh** is now just a safety net, not the primary mechanism

## Recommendation
Use **Option 1 (Hourly)** as it provides:
- ✅ Good balance of responsiveness and efficiency
- ✅ Catches any edge cases within 1 hour
- ✅ 12x reduction in API calls
- ✅ Significantly reduces throttling risk

## Implementation
Update `main.tf` line 143:
```terraform
# FROM:
schedule_expression = "cron(*/5 * * * ? *)"

# TO:
schedule_expression = "cron(0 * * * ? *)"  # Every hour
```