import base64
import json
import pytest
from src.models.node import ProtocolType
from src.parser.manager import parser_manager
from src.parser.ss import ShadowsocksParser
from src.parser.vmess import VMessParser
from src.parser.vless import VLESSParser
from src.parser.trojan import TrojanParser
from src.parser.hysteria2 import Hysteria2Parser
from src.parser.clash_yaml import ClashYamlParser


def test_ss_parser_sip002():
    parser = ShadowsocksParser()
    user_b64 = base64.b64encode(b"aes-256-gcm:mysecretpassword").decode()
    uri = f"ss://{user_b64}@198.51.100.1:8388#Japan-Server"
    node = parser.parse(uri)
    assert node is not None
    assert node.protocol == ProtocolType.SS
    assert node.server == "198.51.100.1"
    assert node.port == 8388
    assert node.method == "aes-256-gcm"
    assert node.password == "mysecretpassword"
    assert node.name == "Japan-Server"


def test_ss_parser_legacy():
    parser = ShadowsocksParser()
    raw = base64.b64encode(b"chacha20-ietf-poly1305:mypass@198.51.100.2:8443").decode()
    uri = f"ss://{raw}#Legacy-Server"
    node = parser.parse(uri)
    assert node is not None
    assert node.protocol == ProtocolType.SS
    assert node.server == "198.51.100.2"
    assert node.port == 8443
    assert node.method == "chacha20-ietf-poly1305"
    assert node.password == "mypass"


def test_vmess_parser():
    parser = VMessParser()
    vmess_dict = {
        "v": "2",
        "ps": "US-VMess-Node",
        "add": "example.vmess.com",
        "port": "443",
        "id": "a3b0c1d2-1234-5678-abcd-ef0123456789",
        "aid": "0",
        "scy": "auto",
        "net": "ws",
        "type": "none",
        "host": "cdn.example.com",
        "path": "/ws-path",
        "tls": "tls",
        "sni": "cdn.example.com"
    }
    b64_json = base64.b64encode(json.dumps(vmess_dict).encode()).decode()
    uri = f"vmess://{b64_json}"
    node = parser.parse(uri)
    assert node is not None
    assert node.protocol == ProtocolType.VMESS
    assert node.name == "US-VMess-Node"
    assert node.server == "example.vmess.com"
    assert node.port == 443
    assert node.uuid == "a3b0c1d2-1234-5678-abcd-ef0123456789"
    assert node.network == "ws"
    assert node.path == "/ws-path"
    assert node.tls is True
    assert node.sni == "cdn.example.com"


def test_vless_reality_parser():
    parser = VLESSParser()
    uri = "vless://uuid-vless-123@hk.vless.net:443?type=grpc&security=reality&pbk=fake-pubkey&sid=123456&serviceName=mygrpc&sni=hk.vless.net&fp=chrome#HK-Reality"
    node = parser.parse(uri)
    assert node is not None
    assert node.protocol == ProtocolType.VLESS
    assert node.name == "HK-Reality"
    assert node.server == "hk.vless.net"
    assert node.port == 443
    assert node.uuid == "uuid-vless-123"
    assert node.network == "grpc"
    assert node.service_name == "mygrpc"
    assert node.tls is True
    assert node.reality is True
    assert node.public_key == "fake-pubkey"
    assert node.short_id == "123456"
    assert node.fingerprint == "chrome"


def test_trojan_parser():
    parser = TrojanParser()
    uri = "trojan://trojan-secret@sg.trojan.com:443?security=tls&type=ws&path=%2Ftrojan-ws&sni=sg.trojan.com#SG-Trojan"
    node = parser.parse(uri)
    assert node is not None
    assert node.protocol == ProtocolType.TROJAN
    assert node.name == "SG-Trojan"
    assert node.password == "trojan-secret"
    assert node.server == "sg.trojan.com"
    assert node.port == 443
    assert node.network == "ws"
    assert node.path == "/trojan-ws"
    assert node.tls is True


def test_hysteria2_parser():
    parser = Hysteria2Parser()
    uri = "hy2://hy2pass@kr.hysteria.net:8443?sni=kr.hysteria.net&obfs=salamander&obfs-password=obfspass#KR-Hy2"
    node = parser.parse(uri)
    assert node is not None
    assert node.protocol == ProtocolType.HYSTERIA2
    assert node.name == "KR-Hy2"
    assert node.auth == "hy2pass"
    assert node.server == "kr.hysteria.net"
    assert node.port == 8443
    assert node.obfs == "salamander"
    assert node.obfs_password == "obfspass"


def test_parser_manager_batch_and_deduplication():
    # 构造包含多协议与重复节点的订阅文本
    user_b64 = base64.b64encode(b"aes-256-gcm:mysecretpassword").decode()
    ss_uri = f"ss://{user_b64}@198.51.100.1:8388#Server1"
    ss_uri_duplicate = f"ss://{user_b64}@198.51.100.1:8388#Server1-Renamed"
    trojan_uri = "trojan://pwd@1.1.1.1:443#TrojanNode"

    raw_batch = f"{ss_uri}\n{ss_uri_duplicate}\n{trojan_uri}"
    nodes = parser_manager.parse_raw_content(raw_batch)
    # 重复节点应被哈希去重
    assert len(nodes) == 2
    assert {n.protocol for n in nodes} == {ProtocolType.SS, ProtocolType.TROJAN}


def test_clash_yaml_parser():
    yaml_content = """
proxies:
  - name: "Clash-SS"
    type: ss
    server: 1.2.3.4
    port: 8388
    cipher: aes-128-gcm
    password: pass
  - name: "Clash-VMess"
    type: vmess
    server: 5.6.7.8
    port: 443
    uuid: 00000000-0000-0000-0000-000000000000
    cipher: auto
    network: ws
    ws-opts:
      path: /ws
"""
    parser = ClashYamlParser()
    nodes = parser.parse_yaml(yaml_content)
    assert len(nodes) == 2
    assert nodes[0].protocol == ProtocolType.SS
    assert nodes[1].protocol == ProtocolType.VMESS
    assert nodes[1].path == "/ws"
