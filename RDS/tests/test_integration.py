"""
Integration tests for RDS Auto-Alarms system.
Tests creation, deletion, and refresh flows using LocalStack.
"""
import os
import json
import time
import boto3
import pytest
from datetime import datetime

# LocalStack endpoint
LOCALSTACK_ENDPOINT = os.environ.get('LOCALSTACK_ENDPOINT', 'http://localhost:4566')

# AWS configuration for LocalStack
AWS_CONFIG = {
    'endpoint_url': LOCALSTACK_ENDPOINT,
    'aws_access_key_id': 'test',
    'aws_secret_access_key': 'test',
    'region_name': 'us-east-1'
}


@pytest.fixture(scope='session')
def aws_clients():
    """Create AWS clients for testing."""
    return {
        'rds': boto3.client('rds', **AWS_CONFIG),
        'cloudwatch': boto3.client('cloudwatch', **AWS_CONFIG),
        'lambda': boto3.client('lambda', **AWS_CONFIG),
        'events': boto3.client('events', **AWS_CONFIG),
        'iam': boto3.client('iam', **AWS_CONFIG),
        'logs': boto3.client('logs', **AWS_CONFIG),
    }


@pytest.fixture(scope='session')
def setup_lambda_functions(aws_clients):
    """Deploy Lambda functions to LocalStack."""
    lambda_client = aws_clients['lambda']
    iam_client = aws_clients['iam']

    # Create IAM role for Lambda
    role_name = 'rds-autoalarms-test-role'

    try:
        role = iam_client.create_role(
            RoleName=role_name,
            AssumeRolePolicyDocument=json.dumps({
                'Version': '2012-10-17',
                'Statement': [{
                    'Effect': 'Allow',
                    'Principal': {'Service': 'lambda.amazonaws.com'},
                    'Action': 'sts:AssumeRole'
                }]
            })
        )
        role_arn = role['Role']['Arn']
    except iam_client.exceptions.EntityAlreadyExistsException:
        role = iam_client.get_role(RoleName=role_name)
        role_arn = role['Role']['Arn']

    # Attach policies
    iam_client.attach_role_policy(
        RoleName=role_name,
        PolicyArn='arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole'
    )

    # Deploy Lambda functions
    lambda_dir = os.path.join(os.path.dirname(__file__), '..', 'Lambda')

    functions_config = [
        {
            'name': 'rds-autoalarms-creation',
            'handler': 'create_alarms_lambda.main.lambda_handler',
            'env': {
                'ACCOUNT_NAME': 'Test',
                'ALARM_ACTIONS': 'arn:aws:sns:us-east-1:000000000000:test-topic',
                'OK_ACTIONS': 'arn:aws:sns:us-east-1:000000000000:test-topic',
                'ACCOUNT_ID_MAPPING': json.dumps({'000000000000': 'Test'}),
                'CUSTOM_METRICS': '{}',
                'LOG_LEVEL': 'DEBUG'
            }
        },
        {
            'name': 'rds-autoalarms-deletion',
            'handler': 'delete_alarms_lambda.main.lambda_handler',
            'env': {
                'ACCOUNT_NAME': 'Test',
                'ACCOUNT_ID_MAPPING': json.dumps({'000000000000': 'Test'}),
                'LOG_LEVEL': 'DEBUG'
            }
        },
        {
            'name': 'rds-autoalarms-refresh',
            'handler': 'refresh_alarms_lambda.main.lambda_handler',
            'env': {
                'CREATION_LAMBDA_NAME': 'rds-autoalarms-creation',
                'LOG_LEVEL': 'DEBUG'
            }
        }
    ]

    deployed_functions = {}

    for func_config in functions_config:
        # Create zip file
        import zipfile
        import io

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for root, dirs, files in os.walk(lambda_dir):
                for file in files:
                    if file.endswith('.py'):
                        file_path = os.path.join(root, file)
                        arc_name = os.path.relpath(file_path, lambda_dir)
                        zip_file.write(file_path, arc_name)

        zip_buffer.seek(0)

        try:
            response = lambda_client.create_function(
                FunctionName=func_config['name'],
                Runtime='python3.12',
                Role=role_arn,
                Handler=func_config['handler'],
                Code={'ZipFile': zip_buffer.read()},
                Timeout=300,
                MemorySize=256,
                Environment={'Variables': func_config['env']}
            )
            deployed_functions[func_config['name']] = response['FunctionArn']
            print(f"✅ Deployed Lambda function: {func_config['name']}")

        except lambda_client.exceptions.ResourceConflictException:
            # Function already exists, update it
            zip_buffer.seek(0)
            lambda_client.update_function_code(
                FunctionName=func_config['name'],
                ZipFile=zip_buffer.read()
            )
            lambda_client.update_function_configuration(
                FunctionName=func_config['name'],
                Environment={'Variables': func_config['env']}
            )
            print(f"🔄 Updated Lambda function: {func_config['name']}")

    return deployed_functions


class TestRDSInstanceAlarms:
    """Test RDS instance alarm creation and deletion."""

    @pytest.fixture
    def test_instance(self, aws_clients):
        """Create a test RDS instance."""
        rds_client = aws_clients['rds']
        instance_id = f'test-instance-{int(time.time())}'

        # Create instance
        rds_client.create_db_instance(
            DBInstanceIdentifier=instance_id,
            DBInstanceClass='db.t3.micro',
            Engine='mysql',
            MasterUsername='admin',
            MasterUserPassword='password123',
            AllocatedStorage=20
        )

        yield instance_id

        # Cleanup
        try:
            rds_client.delete_db_instance(
                DBInstanceIdentifier=instance_id,
                SkipFinalSnapshot=True
            )
        except Exception as e:
            print(f"Cleanup error: {e}")

    def test_create_instance_alarms(self, aws_clients, setup_lambda_functions, test_instance):
        """Test alarm creation for RDS instance."""
        lambda_client = aws_clients['lambda']
        cloudwatch_client = aws_clients['cloudwatch']

        # Invoke creation Lambda
        payload = {
            'resource_type': 'instance',
            'identifier': test_instance
        }

        response = lambda_client.invoke(
            FunctionName='rds-autoalarms-creation',
            InvocationType='RequestResponse',
            Payload=json.dumps(payload)
        )

        result = json.loads(response['Payload'].read())
        print(f"Creation response: {result}")

        assert response['StatusCode'] == 200

        # Wait a bit for alarms to be created
        time.sleep(2)

        # Verify alarms were created
        alarms = cloudwatch_client.describe_alarms(
            AlarmNamePrefix=f'Test: aws/rds {test_instance}'
        )

        assert len(alarms['MetricAlarms']) > 0, "No alarms were created"
        print(f"✅ Created {len(alarms['MetricAlarms'])} alarms for instance")

        # Verify alarm dimensions
        for alarm in alarms['MetricAlarms']:
            dimensions = alarm.get('Dimensions', [])
            assert any(d['Name'] == 'DBInstanceIdentifier' and d['Value'] == test_instance
                      for d in dimensions), "Alarm dimensions are incorrect"

    def test_delete_instance_alarms(self, aws_clients, setup_lambda_functions, test_instance):
        """Test alarm deletion for RDS instance."""
        lambda_client = aws_clients['lambda']
        cloudwatch_client = aws_clients['cloudwatch']

        # First create alarms
        create_payload = {
            'resource_type': 'instance',
            'identifier': test_instance
        }
        lambda_client.invoke(
            FunctionName='rds-autoalarms-creation',
            InvocationType='RequestResponse',
            Payload=json.dumps(create_payload)
        )

        time.sleep(2)

        # Invoke deletion Lambda
        delete_payload = {
            'resource_type': 'instance',
            'identifier': test_instance
        }

        response = lambda_client.invoke(
            FunctionName='rds-autoalarms-deletion',
            InvocationType='RequestResponse',
            Payload=json.dumps(delete_payload)
        )

        result = json.loads(response['Payload'].read())
        print(f"Deletion response: {result}")

        assert response['StatusCode'] == 200

        # Wait a bit for alarms to be deleted
        time.sleep(2)

        # Verify alarms were deleted
        alarms = cloudwatch_client.describe_alarms(
            AlarmNamePrefix=f'Test: aws/rds {test_instance}'
        )

        assert len(alarms['MetricAlarms']) == 0, "Alarms were not deleted"
        print(f"✅ Deleted all alarms for instance")


class TestRDSClusterAlarms:
    """Test RDS cluster alarm creation and deletion."""

    @pytest.fixture
    def test_cluster(self, aws_clients):
        """Create a test RDS cluster."""
        rds_client = aws_clients['rds']
        cluster_id = f'test-cluster-{int(time.time())}'

        # Create cluster
        rds_client.create_db_cluster(
            DBClusterIdentifier=cluster_id,
            Engine='aurora-mysql',
            MasterUsername='admin',
            MasterUserPassword='password123'
        )

        yield cluster_id

        # Cleanup
        try:
            rds_client.delete_db_cluster(
                DBClusterIdentifier=cluster_id,
                SkipFinalSnapshot=True
            )
        except Exception as e:
            print(f"Cleanup error: {e}")

    def test_create_cluster_alarms(self, aws_clients, setup_lambda_functions, test_cluster):
        """Test alarm creation for RDS cluster."""
        lambda_client = aws_clients['lambda']
        cloudwatch_client = aws_clients['cloudwatch']

        # Invoke creation Lambda
        payload = {
            'resource_type': 'cluster',
            'identifier': test_cluster
        }

        response = lambda_client.invoke(
            FunctionName='rds-autoalarms-creation',
            InvocationType='RequestResponse',
            Payload=json.dumps(payload)
        )

        result = json.loads(response['Payload'].read())
        print(f"Creation response: {result}")

        assert response['StatusCode'] == 200

        # Wait for alarms
        time.sleep(2)

        # Verify cluster-level alarms
        alarms = cloudwatch_client.describe_alarms(
            AlarmNamePrefix=f'Test: aws/rds {test_cluster}'
        )

        assert len(alarms['MetricAlarms']) > 0, "No cluster alarms were created"
        print(f"✅ Created {len(alarms['MetricAlarms'])} alarms for cluster")


class TestRefreshFlow:
    """Test the refresh flow."""

    def test_refresh_all_resources(self, aws_clients, setup_lambda_functions):
        """Test refreshing all RDS resources."""
        lambda_client = aws_clients['lambda']

        # Invoke refresh Lambda
        payload = {'refresh_type': 'all'}

        response = lambda_client.invoke(
            FunctionName='rds-autoalarms-refresh',
            InvocationType='RequestResponse',
            Payload=json.dumps(payload)
        )

        result = json.loads(response['Payload'].read())
        print(f"Refresh response: {result}")

        assert response['StatusCode'] == 200
        print(f"Refresh completed successfully")


class TestDocDBAlarms:
    """Test DocDB alarm creation with correct namespace."""

    @pytest.fixture
    def test_docdb_cluster(self, aws_clients):
        """Create a test DocDB cluster."""
        rds_client = aws_clients['rds']
        cluster_id = f'test-docdb-{int(time.time())}'

        # Create DocDB cluster
        rds_client.create_db_cluster(
            DBClusterIdentifier=cluster_id,
            Engine='docdb',
            MasterUsername='admin',
            MasterUserPassword='password123'
        )

        yield cluster_id

        # Cleanup
        try:
            rds_client.delete_db_cluster(
                DBClusterIdentifier=cluster_id,
                SkipFinalSnapshot=True
            )
        except Exception as e:
            print(f"Cleanup error: {e}")

    def test_create_docdb_cluster_alarms(self, aws_clients, setup_lambda_functions, test_docdb_cluster):
        """Test alarm creation for DocDB cluster uses correct namespace."""
        lambda_client = aws_clients['lambda']
        cloudwatch_client = aws_clients['cloudwatch']

        # Invoke creation Lambda
        payload = {
            'resource_type': 'cluster',
            'identifier': test_docdb_cluster
        }

        response = lambda_client.invoke(
            FunctionName='rds-autoalarms-creation',
            InvocationType='RequestResponse',
            Payload=json.dumps(payload)
        )

        result = json.loads(response['Payload'].read())
        print(f"DocDB creation response: {result}")

        assert response['StatusCode'] == 200

        # Wait for alarms
        time.sleep(2)

        # Verify DocDB cluster alarms use aws/docdb prefix
        alarms = cloudwatch_client.describe_alarms(
            AlarmNamePrefix=f'Test: aws/docdb {test_docdb_cluster}'
        )

        assert len(alarms['MetricAlarms']) > 0, "No DocDB cluster alarms were created"
        print(f"Created {len(alarms['MetricAlarms'])} DocDB cluster alarms with correct namespace")

        # Verify namespace is AWS/DocDB
        for alarm in alarms['MetricAlarms']:
            assert alarm['Namespace'] == 'AWS/DocDB', \
                f"DocDB alarm should use AWS/DocDB namespace, got {alarm['Namespace']}"
            print(f"  Alarm: {alarm['AlarmName']} - Namespace: {alarm['Namespace']}")

        print("DocDB cluster alarms use correct AWS/DocDB namespace")


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-s'])
