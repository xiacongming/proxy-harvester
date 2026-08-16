import json
import yaml
from src.exporter.clash import ClashExporter
from src.exporter.singbox import SingboxExporter
from src.models.node import CanonicalNode, ProtocolType


def test_singbox_export():
    exporter = SingboxExporter()
    nodes = [
        CanonicalNode(
            name="HK-SS",
            protocol=ProtocolType.SS,
            server="1.2.3.4",
            port=8388,
            method="aes-128-gcm",
            password="pwd",
        ),
        CanonicalNode(
            name="US-VLESS-Reality",
            protocol=ProtocolType.VLESS,
            server="5.6.7.8",
            port=443,
            uuid="11111111-2222-3333-4444-555555555555",
            network="grpc",
            service_name="grpc-service",
            tls=True,
            reality=True,
            public_key="pubkey123",
            short_id="sid456",
            sni="google.com",
        ),
    ]

    config = exporter.export_full_config(nodes, mixed_port=7890)
    assert "outbounds" in config
    assert "inbounds" in config
    assert config["inbounds"][0]["listen_port"] == 7890

    # 检查策略组与节点
    tags = [ob["tag"] for ob in config["outbounds"]]
    assert "PROXY" in tags
    assert "AUTO" in tags
    assert "HK-SS" in tags
    assert "US-VLESS-Reality" in tags


def test_clash_export():
    exporter = ClashExporter()
    nodes = [
        CanonicalNode(
            name="SG-VMess-WS",
            protocol=ProtocolType.VMESS,
            server="9.9.9.9",
            port=443,
            uuid="aaaa-bbbb-cccc-dddd",
            network="ws",
            path="/ws",
            tls=True,
            sni="sg.cdn.com",
        ),
        CanonicalNode(
            name="JP-Trojan",
            protocol=ProtocolType.TROJAN,
            server="8.8.8.8",
            port=443,
            password="trojan-pass",
            sni="jp.domain.com",
        ),
    ]

    yaml_str = exporter.export_full_config(nodes, mixed_port=7890)
    data = yaml.safe_load(yaml_str)

    assert "proxies" in data
    assert "proxy-groups" in data
    assert len(data["proxies"]) == 2
    assert data["proxies"][0]["name"] == "SG-VMess-WS"
    assert data["proxies"][0]["type"] == "vmess"
    assert data["proxies"][1]["name"] == "JP-Trojan"
    assert data["proxies"][1]["type"] == "trojan"
