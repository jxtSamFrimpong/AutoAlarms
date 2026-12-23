from types import SimpleNamespace

REGION = "eu-west-1"


class Kafka:
    """moto's MSK, plus what it lacks: broker lists, changing states and monitoring levels."""

    def __init__(self, aws):
        self.client = aws.client("kafka", region_name=REGION)
        self.arns, self.brokers, self.states, self.details = {}, {}, {}, {}
        aws.events.register("after-call.kafka.ListClustersV2", self._clusters)
        aws.events.register("before-call.kafka.ListNodes", self._nodes)

    def create(self, name="orders", brokers=(1, 2, 3), size="kafka.m5.large", **extra):
        nodes = {
            "InstanceType": size,
            "ClientSubnets": ["a", "b", "c"],
            "StorageInfo": {"EbsStorageInfo": {"VolumeSize": 100}},
        }
        self.arns[name] = self.client.create_cluster_v2(
            ClusterName=name,
            Tags={"env": "prod"},
            Provisioned={
                "BrokerNodeGroupInfo": nodes,
                "KafkaVersion": "3.6.0",
                "NumberOfBrokerNodes": len(brokers),
            },
        )["ClusterArn"]
        self.brokers[name], self.states[name] = list(brokers), "ACTIVE"
        self.details[name] = extra

    def serverless(self, name):
        self.client.create_cluster_v2(
            ClusterName=name, Serverless={"VpcConfigs": [{"SubnetIds": ["a"]}]}
        )

    def delete(self, name):
        self.client.delete_cluster(ClusterArn=self.arns.pop(name))

    def _clusters(self, parsed, **_):
        for cluster in parsed["ClusterInfoList"]:
            name = cluster["ClusterName"]
            cluster["State"] = self.states.get(name, "ACTIVE")
            cluster.get("Provisioned", {}).update(self.details.get(name, {}))

    def _nodes(self, params, **_):
        [name] = [n for n, arn in self.arns.items() if arn.split("/")[-1] in params["url_path"]]
        assert self.states[name] not in ("CREATING", "DELETING", "FAILED")
        nodes = [{"BrokerNodeInfo": {"BrokerId": float(b)}} for b in self.brokers[name]]
        return SimpleNamespace(status_code=200), {
            "NodeInfoList": [*nodes, {"ZookeeperNodeInfo": {}}]
        }
