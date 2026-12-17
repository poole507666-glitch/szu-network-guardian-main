import socket
import unittest
from unittest.mock import Mock, patch

from szu_guardian.direct_network import (
    AdapterDnsConfig,
    DIRECT_DNS_SERVERS,
    DirectRoute,
    local_ipv4_candidates,
    system_dns_servers,
)


class DirectNetworkTests(unittest.TestCase):
    @patch("szu_guardian.direct_network.windows_adapter_dns_configs")
    def test_fake_ip_and_link_local_addresses_are_excluded(
        self,
        windows_adapter_dns_configs,
    ):
        windows_adapter_dns_configs.return_value = []
        with patch("szu_guardian.direct_network.psutil.net_if_addrs", return_value={}), patch.object(
            socket,
            "gethostbyname_ex",
            return_value=(
                "test-pc",
                [],
                ["198.18.0.1", "169.254.1.2", "172.30.8.9", "192.168.1.8"],
            ),
        ):
            result = local_ipv4_candidates()

        self.assertEqual(result, ["172.30.8.9", "192.168.1.8"])

    @patch("szu_guardian.direct_network.windows_adapter_dns_configs", return_value=[])
    @patch("szu_guardian.direct_network.psutil.net_if_stats")
    @patch("szu_guardian.direct_network.psutil.net_if_addrs")
    def test_active_interfaces_prefer_campus_and_skip_tunnels(self, addrs, stats, _win):
        def ip(address):
            return Mock(family=socket.AF_INET, address=address)

        addrs.return_value = {
            "eth0": [ip("192.168.1.10")],
            "en0": [ip("172.30.1.5"), ip("172.30.1.5"), ip("198.18.10.1")],
            "wlan0": [ip("172.30.2.6")],
            "utun3": [ip("10.99.0.8")],
        }
        stats.return_value = {"wlan0": Mock(isup=False)}
        self.assertEqual(local_ipv4_candidates(), ["172.30.1.5", "192.168.1.10"])

    @patch("szu_guardian.direct_network.sys.platform", "linux")
    @patch("szu_guardian.direct_network.Path.read_text")
    def test_linux_dns_skips_local_stub(self, read):
        read.side_effect = [
            "nameserver 127.0.0.53\n",
            FileNotFoundError(),
            "nameserver 10.0.0.2 # campus\nnameserver 10.0.0.2\n",
        ]
        self.assertEqual(system_dns_servers(), ("10.0.0.2",))

    @patch("szu_guardian.direct_network.sys.platform", "darwin")
    @patch("szu_guardian.direct_network.subprocess.run")
    def test_macos_resolver_and_fallback(self, run):
        run.return_value.stdout = "nameserver[0] : 198.18.0.1\nnameserver[1] : 10.1.1.2"
        self.assertEqual(system_dns_servers(), ("10.1.1.2",))
        run.side_effect = FileNotFoundError()
        self.assertEqual(system_dns_servers(), ())

    def test_rewrite_url_uses_direct_dns_result_and_preserves_host(self):
        route = DirectRoute("172.30.8.9")
        route._cache["net.szu.edu.cn"] = ["172.31.63.36"]

        url, host = route.rewrite_url(
            "https://net.szu.edu.cn/cgi-bin/get_challenge?callback=_"
        )

        self.assertEqual(host, "net.szu.edu.cn")
        self.assertEqual(
            url,
            "https://172.31.63.36/cgi-bin/get_challenge?callback=_",
        )

    @patch("szu_guardian.direct_network.query_a_record")
    @patch("szu_guardian.direct_network.windows_adapter_dns_configs")
    def test_discover_prefers_dns_from_the_matching_adapter(
        self,
        adapter_configs,
        query_a_record,
    ):
        adapter_configs.return_value = [
            AdapterDnsConfig(
                source_ip="172.30.230.97",
                dns_servers=("202.96.134.133", "202.96.128.166"),
            )
        ]
        query_a_record.return_value = ["172.31.63.36"]

        route = DirectRoute.discover()

        self.assertEqual(route.source_ip, "172.30.230.97")
        self.assertEqual(
            route.dns_servers,
            ("202.96.134.133", "202.96.128.166", *DIRECT_DNS_SERVERS),
        )
        query_a_record.assert_called_once_with(
            "net.szu.edu.cn",
            "202.96.134.133",
            "172.30.230.97",
        )

    @patch("szu_guardian.direct_network.windows_adapter_dns_configs")
    def test_local_candidates_exclude_fake_ip_adapter(self, adapter_configs):
        adapter_configs.return_value = [
            AdapterDnsConfig("172.30.230.97", ("202.96.134.133",)),
        ]

        self.assertEqual(local_ipv4_candidates(), ["172.30.230.97"])


if __name__ == "__main__":
    unittest.main()
