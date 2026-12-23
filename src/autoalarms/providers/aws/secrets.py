"""Read the secrets that the configuration refers to."""

from autoalarms.core.models import Target
from autoalarms.providers.aws.clients import Clients


def read_secret(clients: Clients, home: Target, reference: str) -> str:
    """Resolve ``ssm:NAME`` or ``secretsmanager:NAME``."""
    store, _, name = reference.partition(":")
    if store == "ssm":
        found = clients.get("ssm", home).get_parameter(Name=name, WithDecryption=True)
        return str(found["Parameter"]["Value"])
    return str(clients.get("secretsmanager", home).get_secret_value(SecretId=name)["SecretString"])
