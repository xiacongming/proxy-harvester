import pytest
from src.core.runner import CoreRunner
from src.models.node import CanonicalNode, ProtocolType


def test_generate_single_node_config():
    runner = CoreRunner()
    node = CanonicalNode(
        name="Test-SS",
        protocol=ProtocolType.SS,
        server="1.2.3.4",
        port=8388,
        method="aes-128-gcm",
        password="pwd",
    )
    cfg = runner.generate_single_node_config(node)
    assert "inbounds" in cfg
    assert "outbounds" in cfg
    assert cfg["inbounds"][0]["listen_port"] == 7890
    assert cfg["outbounds"][0]["type"] == "shadowsocks"
    assert cfg["outbounds"][0]["server"] == "1.2.3.4"
    assert cfg["route"]["final"] == "Test-SS"
