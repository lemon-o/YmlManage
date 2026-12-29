import os
import re
import socket
import subprocess
import tempfile
import shutil
import asyncio
import time
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import httpx
import ruamel.yaml

from .config import DEFAULT_TEST_URL

# Mihomo 官方核心路径
BIN_DIR = Path(__file__).resolve().parent.parent / "bin"
MIHOMO_PATH = BIN_DIR / ("mihomo.exe" if os.name == "nt" else "mihomo")

# 常见机场公告、广告与非节点关键词
AD_KEYWORDS_REGEX = re.compile(
    r"(官网|文档|客户端|更新|电报|群|防失联|剩余|流量|到期|重置|通知|公告|发布页|地址|说明|测试|套餐|channel|t\.me|http)",
    re.IGNORECASE
)

# 常见虚假/占位 IP
FAKE_IPS = {"1.1.1.1", "2.2.2.2", "127.0.0.1", "0.0.0.0", "8.8.8.8", "8.8.4.4"}

# Cloudflare 边缘机房 IATA 代码 (colo) -> ISO 两位国家代码映射
# 用于识别 Cloudflare WARP / MASQUE 节点的真实接入机房国家（避免 WARP RFC 8805 地理回源把 loc 伪装为 CN）
CF_COLO_COUNTRY_MAP: Dict[str, str] = {
    # 亚太
    "HKG": "HK", "MFM": "MO",
    "TPE": "TW", "KHH": "TW",
    "NRT": "JP", "KIX": "JP", "FUK": "JP", "OKA": "JP", "HND": "JP",
    "ICN": "KR", "GMP": "KR", "PUS": "KR",
    "SIN": "SG", "KUL": "MY", "JHB": "MY", "PEN": "MY",
    "BKK": "TH", "CNX": "TH", "URT": "TH",
    "SGN": "VN", "HAN": "VN", "DAD": "VN",
    "MNL": "PH", "CEB": "PH", "CGY": "PH",
    "CGK": "ID", "DPS": "ID", "JOG": "ID",
    "BOM": "IN", "DEL": "IN", "MAA": "IN", "BLR": "IN", "HYD": "IN", "CCU": "IN", "AMD": "IN", "PNQ": "IN", "COK": "IN",
    "SYD": "AU", "MEL": "AU", "BNE": "AU", "PER": "AU", "ADL": "AU", "CBR": "AU", "HBA": "AU",
    "AKL": "NZ", "CHC": "NZ",
    "KHI": "PK", "LHE": "PK", "ISB": "PK", "DAC": "BD", "CMB": "LK", "KTM": "NP",
    "PNH": "KH", "VTE": "LA", "ULN": "MN", "GUM": "GU",
    # 北美
    "LAX": "US", "SJC": "US", "SFO": "US", "SEA": "US", "PDX": "US", "SAN": "US", "LAS": "US", "PHX": "US", "SLC": "US", "DEN": "US",
    "DFW": "US", "IAH": "US", "AUS": "US", "SAT": "US", "ORD": "US", "MSP": "US", "MCI": "US", "STL": "US", "DTW": "US", "IND": "US", "CMH": "US", "CLE": "US",
    "ATL": "US", "MIA": "US", "TPA": "US", "MCO": "US", "TLH": "US", "CLT": "US", "RDU": "US", "BNA": "US", "MEM": "US",
    "IAD": "US", "EWR": "US", "JFK": "US", "LGA": "US", "PHL": "US", "BOS": "US", "BUF": "US", "PIT": "US", "RIC": "US", "ORF": "US",
    "HNL": "US", "ANC": "US", "OMA": "US", "OKC": "US", "ABQ": "US", "SMF": "US", "TUS": "US",
    "YYZ": "CA", "YVR": "CA", "YUL": "CA", "YYC": "CA", "YWG": "CA", "YOW": "CA", "YHZ": "CA", "YXE": "CA",
    "MEX": "MX", "QRO": "MX", "GDL": "MX", "MTY": "MX",
    # 欧洲
    "LHR": "GB", "MAN": "GB", "EDI": "GB", "BHX": "GB",
    "FRA": "DE", "MUC": "DE", "DUS": "DE", "TXL": "DE", "BER": "DE", "HAM": "DE", "STR": "DE",
    "AMS": "NL", "RTM": "NL",
    "CDG": "FR", "MRS": "FR", "LYS": "FR", "BOD": "FR",
    "DUB": "IE", "BRU": "BE", "LUX": "LU", "ZRH": "CH", "GVA": "CH", "VIE": "AT",
    "MAD": "ES", "BCN": "ES", "LIS": "PT", "MXP": "IT", "FCO": "IT", "PMO": "IT",
    "ARN": "SE", "GOT": "SE", "OSL": "NO", "CPH": "DK", "HEL": "FI", "KEF": "IS",
    "WAW": "PL", "PRG": "CZ", "BUD": "HU", "BTS": "SK", "OTP": "RO", "SOF": "BG", "ATH": "GR", "SKG": "GR",
    "ZAG": "HR", "BEG": "RS", "LJU": "SI", "TLL": "EE", "RIX": "LV", "VNO": "LT", "KBP": "UA", "KIV": "MD",
    "IST": "TR", "ADB": "TR", "ESB": "TR",
    "DME": "RU", "LED": "RU", "KJA": "RU",
    # 中东 & 非洲
    "DXB": "AE", "AUH": "AE", "DOH": "QA", "RUH": "SA", "JED": "SA", "DMM": "SA", "KWI": "KW", "BAH": "BH", "MCT": "OM", "TLV": "IL", "AMM": "JO",
    "JNB": "ZA", "CPT": "ZA", "DUR": "ZA", "CAI": "EG", "CMN": "MA", "LOS": "NG", "NBO": "KE",
    # 南美
    "GRU": "BR", "GIG": "BR", "FOR": "BR", "BSB": "BR", "POA": "BR", "CWB": "BR", "REC": "BR", "CNF": "BR",
    "EZE": "AR", "COR": "AR", "SCL": "CL", "BOG": "CO", "MDE": "CO", "LIM": "PE", "UIO": "EC", "PTY": "PA", "SJO": "CR", "MVD": "UY",
}


def is_ad_or_fake_node(node: Dict[str, Any]) -> bool:
    """快速识别广告、非节点或占位虚假节点"""
    name = str(node.get("name", "")).strip()
    server = str(node.get("server", "")).strip().lower()

    if AD_KEYWORDS_REGEX.search(name):
        return True

    if server in FAKE_IPS:
        return True

    return False


def is_ip_address(val: str) -> bool:
    """判断字符串是否为标准 IPv4 格式"""
    v = str(val).strip()
    try:
        socket.inet_aton(v)
        return True
    except Exception:
        return False


async def resolve_domains_via_doh(domains: List[str]) -> Dict[str, str]:
    """
    通过国内公共 DoH (阿里 DNS / 腾讯 DNS HTTPS 端口 443) 解析节点真实公网 IP，
    彻底避开本地 Windows / 软路由 / 旁路由对 UDP 53 端口的 Fake-IP (198.18.x.x) 劫持。
    """
    hosts = {}
    unique_domains = list(set(d.strip() for d in domains if d and not is_ip_address(d)))
    if not unique_domains:
        return hosts

    async with httpx.AsyncClient(
        timeout=3.5,
        trust_env=False,
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10)
    ) as client:
        async def resolve_one(domain: str):
            # 优先使用阿里云 DoH (HTTP/2 over TLS 443)
            try:
                res = await client.get(f"https://223.5.5.5/resolve?name={domain}&type=A")
                if res.status_code == 200:
                    ans = res.json().get("Answer", [])
                    ips = [a["data"] for a in ans if a.get("type") == 1]
                    if ips:
                        hosts[domain] = ips[0]
                        return
            except Exception:
                pass

            # 备用腾讯云 DoH
            try:
                res = await client.get(
                    "https://doh.pub/dns-query",
                    params={"name": domain, "type": "A"},
                    headers={"accept": "application/dns-json"}
                )
                if res.status_code == 200:
                    ans = res.json().get("Answer", [])
                    ips = [a["data"] for a in ans if a.get("type") == 1]
                    if ips:
                        hosts[domain] = ips[0]
            except Exception:
                pass

        await asyncio.gather(*(resolve_one(d) for d in unique_domains))
    return hosts


def find_free_port() -> int:
    """动态获取可用本地端口"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class MihomoSession:
    """
    管理 Mihomo 核心后台测试进程，支持：
    1. 快速并发延迟探测与死节点过滤 (测完延迟立即生成卡片)
    2. 保持会话供前端卡片逐一快速测速，按需切换 GLOBAL 代理
    3. 自动闲置超时释放资源
    """
    def __init__(self):
        self.proc: Optional[subprocess.Popen] = None
        self.temp_dir: Optional[str] = None
        self.ext_port: Optional[int] = None
        self.mixed_port: Optional[int] = None
        self.worker_ports: List[int] = []
        self.proxy_keys: List[str] = []
        self.node_mapping: Dict[str, Dict[str, Any]] = {}
        self.pruned_nodes: List[Dict[str, Any]] = []
        self.last_active: float = time.time()
        self._lock = asyncio.Lock()

    def is_alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        if self.proc:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=1.5)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
            self.proc = None
        if self.temp_dir and os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)
            self.temp_dir = None
        self.worker_ports.clear()
        self.proxy_keys.clear()
        self.node_mapping.clear()
        self.pruned_nodes.clear()

    def _run_mihomo_config_test(self, config: Dict[str, Any], config_path: str) -> Tuple[bool, str]:
        """写入配置并用 mihomo -t 快速校验，返回 (是否通过, 日志输出)"""
        yaml = ruamel.yaml.YAML()
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config, f)
        try:
            r = subprocess.run(
                [str(MIHOMO_PATH), "-t", "-f", config_path, "-d", self.temp_dir],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=8
            )
            return r.returncode == 0, f"{r.stdout}\n{r.stderr}"
        except Exception as e:
            return False, str(e)

    def _validate_and_prune_proxies(
        self,
        base_config: Dict[str, Any],
        test_proxies: List[Dict[str, Any]],
        config_path: str
    ) -> List[Dict[str, Any]]:
        """
        使用 mihomo -t 校验节点列表；若存在个别当前内核不支持的协议或异常节点，
        自动剔除问题节点，避免整个 Mihomo 进程启动失败导致全部节点误判超时。
        """
        current = list(test_proxies)
        if not current:
            return []

        cfg = dict(base_config)
        cfg["proxies"] = current
        ok, output = self._run_mihomo_config_test(cfg, config_path)
        if ok:
            return current

        # 第一阶段：根据 Mihomo 报错信息精准批量/单条剔除（最多迭代 20 轮）
        for _ in range(20):
            if not current:
                return []

            removed = False
            # 1) 不支持的协议类型：整类剔除，如 unsupported proxy type: openvpn / masque
            m_type = re.search(r"unsupported proxy type:\s*([a-zA-Z0-9_-]+)", output, re.IGNORECASE)
            if m_type:
                bad_type = m_type.group(1).strip().lower()
                next_list = [p for p in current if str(p.get("type", "")).strip().lower() != bad_type]
                if len(next_list) < len(current):
                    current = next_list
                    removed = True

            # 2) 报错点名了具体节点 key：如 proxy [P_42_openvpn] ...
            if not removed:
                m_key = re.search(r"proxy\s+\[(P_\d+_[^\]]+)\]", output)
                if m_key:
                    bad_key = m_key.group(1)
                    next_list = [p for p in current if p.get("name") != bad_key]
                    if len(next_list) < len(current):
                        current = next_list
                        removed = True

            # 3) 报错点名了节点下标：如 proxy 12: ...
            if not removed:
                m_idx = re.search(r"proxy\s+(\d+)\s*:", output)
                if m_idx:
                    bad_idx = int(m_idx.group(1))
                    if 0 <= bad_idx < len(current):
                        current.pop(bad_idx)
                        removed = True

            if not removed:
                break

            cfg = dict(base_config)
            cfg["proxies"] = current
            ok, output = self._run_mihomo_config_test(cfg, config_path)
            if ok:
                return current

        # 第二阶段：若报错无法直接定位，采用二分法快速隔离并剔除坏节点
        def filter_valid_batch(batch: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            if not batch:
                return []
            c = dict(base_config)
            c["proxies"] = batch
            batch_ok, _ = self._run_mihomo_config_test(c, config_path)
            if batch_ok:
                return batch
            if len(batch) == 1:
                return []
            mid = len(batch) // 2
            return filter_valid_batch(batch[:mid]) + filter_valid_batch(batch[mid:])

        return filter_valid_batch(current)

    async def start(
        self,
        nodes: List[Dict[str, Any]],
        geo_workers: int = 0,
        relay_proxies: Optional[List[Dict[str, Any]]] = None
    ) -> bool:
        async with self._lock:
            self.stop()
            if not MIHOMO_PATH.exists():
                return False

            self.ext_port = find_free_port()
            self.mixed_port = find_free_port()
            self.temp_dir = tempfile.mkdtemp(prefix="mihomo_session_")

            test_proxies = []
            self.node_mapping = {}
            self.proxy_keys = []
            self.pruned_nodes = []

            # 测速临时配置中需要剥离的外部引用/非内核字段（不修改原始节点字典）
            strip_test_keys = (
                "dialer-proxy",
                "interface-name",
                "delay",
                "proxy_key",
                "real_country_code",
                "real_ip",
                "is_filtered",
                "filter_reason",
                "sub_source",
                "_probe_id",
            )

            # 检查本批待测节点中是否包含链式落地节点（带 dialer-proxy）
            has_landing_in_batch = any(
                isinstance(n, dict)
                and not is_ad_or_fake_node(n)
                and bool(n.get("dialer-proxy") and str(n.get("dialer-proxy")).strip())
                for n in nodes
            )

            # 若包含链式落地节点且传入了母本前置节点，则构造跳板节点与 RELAY_AUTO 自动选优中转组
            relay_proxy_dicts: List[Dict[str, Any]] = []
            relay_proxy_keys: List[str] = []
            if has_landing_in_batch and relay_proxies:
                for r_idx, rp in enumerate(relay_proxies):
                    if not isinstance(rp, dict) or is_ad_or_fake_node(rp):
                        continue
                    # 跳过同样带 dialer-proxy 的落地节点与重型隧道，优先用稳定高速的自建/普通节点当跳板
                    if rp.get("dialer-proxy") and str(rp.get("dialer-proxy")).strip():
                        continue
                    if str(rp.get("type") or "").strip().lower() in ("openvpn", "masque"):
                        continue
                    rc = dict(rp)
                    for sk in strip_test_keys:
                        rc.pop(sk, None)
                    r_key = f"R_{r_idx}_{rc.get('type', 'relay')}"
                    rc["name"] = r_key
                    if not rc.get("sni") and rc.get("server"):
                        rc["sni"] = rc.get("server")
                    rc["skip-cert-verify"] = True
                    relay_proxy_dicts.append(rc)
                    relay_proxy_keys.append(r_key)
                    if len(relay_proxy_dicts) >= 8:
                        break

            use_relay_group = len(relay_proxy_dicts) > 0
            landing_keys: List[str] = []
            normal_keys: List[str] = []

            for idx, n in enumerate(nodes):
                if is_ad_or_fake_node(n):
                    continue
                is_landing = bool(n.get("dialer-proxy") and str(n.get("dialer-proxy")).strip())
                c = dict(n)
                for sk in strip_test_keys:
                    c.pop(sk, None)
                node_key = f"P_{idx}_{c.get('type', 'node')}"
                c["name"] = node_key
                if not c.get("sni") and c.get("server"):
                    c["sni"] = c.get("server")
                c["skip-cert-verify"] = True
                # 链式落地节点在测速时自动借用母本跳板组 RELAY_AUTO，避免大陆直连 OpenVPN 全部超时
                if is_landing and use_relay_group:
                    c["dialer-proxy"] = "RELAY_AUTO"
                test_proxies.append(c)
                self.node_mapping[node_key] = n
                if is_landing:
                    landing_keys.append(node_key)
                else:
                    normal_keys.append(node_key)

            # 测速顺序：优先测试落地节点，再测试前置/普通节点，避免前置大批量 UDP 触发上游限流后导致落地节点测不出来
            self.proxy_keys = landing_keys + normal_keys

            if not test_proxies:
                return False

            # 通过公共 DoH 获取节点服务器（含跳板节点）的真实公网 IP，注入 hosts，免疫本地 Fake-IP 欺骗
            target_domains = [
                p.get("server")
                for p in (test_proxies + relay_proxy_dicts)
                if p.get("server")
            ]
            hosts_map = await resolve_domains_via_doh(target_domains)

            base_config: Dict[str, Any] = {
                "mixed-port": self.mixed_port,
                "external-controller": f"127.0.0.1:{self.ext_port}",
                "mode": "global",
                "log-level": "silent",
                "unified-delay": True,
                "tcp-concurrent": True,
                "hosts": hosts_map,
                "dns": {
                    "enable": True,
                    "ipv6": False,
                    "enhanced-mode": "redir-host",
                    "nameserver": [
                        "https://223.5.5.5/dns-query",
                        "https://doh.pub/dns-query"
                    ]
                }
            }

            config_path = os.path.join(self.temp_dir, "config.yaml")

            # 若启用了母本跳板组，先校验跳板节点，确保 RELAY_AUTO 合法可用
            valid_relays: List[Dict[str, Any]] = []
            if use_relay_group:
                valid_relays = await asyncio.to_thread(
                    self._validate_and_prune_proxies,
                    base_config,
                    relay_proxy_dicts,
                    config_path
                )
                if valid_relays:
                    base_config["proxy-groups"] = [{
                        "name": "RELAY_AUTO",
                        "type": "url-test",
                        "url": DEFAULT_TEST_URL,
                        "interval": 300,
                        "tolerance": 50,
                        "lazy": False,
                        "proxies": [r["name"] for r in valid_relays]
                    }]
                else:
                    # 跳板节点全部无效时，退回剥离 dialer-proxy
                    for p in test_proxies:
                        p.pop("dialer-proxy", None)

            # 预检并自动剔除当前内核无法解析的单个坏节点/不支持协议，避免拖垮整批测速
            combined_for_validate = valid_relays + test_proxies
            valid_combined = await asyncio.to_thread(
                self._validate_and_prune_proxies,
                base_config,
                combined_for_validate,
                config_path
            )
            relay_key_set = {r["name"] for r in valid_relays}
            valid_proxies = [p for p in valid_combined if p["name"] not in relay_key_set]
            valid_keys = {p["name"] for p in valid_proxies}
            for k in self.proxy_keys:
                if k not in valid_keys:
                    orig = self.node_mapping.pop(k, None)
                    if orig is not None:
                        orig["delay"] = -1
                        orig["proxy_key"] = k
                        self.pruned_nodes.append(orig)
            # 保持「落地节点优先，普通节点在后」的顺序
            self.proxy_keys = [k for k in self.proxy_keys if k in valid_keys]

            if not valid_proxies:
                self.stop()
                return False

            config = dict(base_config)
            config["proxies"] = valid_relays + valid_proxies

            # 仅在需要探测真实落地国家时，才启用并发 HTTP Listener 工作池，普通延迟测速零开销
            if geo_workers > 0:
                worker_count = max(1, min(geo_workers, len(self.proxy_keys)))
                self.worker_ports = [find_free_port() for _ in range(worker_count)]
                worker_groups = list(config.get("proxy-groups") or [])
                worker_listeners = []
                group_candidates = self.proxy_keys + ["DIRECT"]
                for i, w_port in enumerate(self.worker_ports):
                    grp_name = f"GEO_W_{i}"
                    worker_groups.append({
                        "name": grp_name,
                        "type": "select",
                        "proxies": group_candidates
                    })
                    worker_listeners.append({
                        "name": f"GEO_L_{i}",
                        "type": "http",
                        "port": w_port,
                        "listen": "127.0.0.1",
                        "proxy": grp_name
                    })
                config["mode"] = "rule"
                config["proxy-groups"] = worker_groups
                config["listeners"] = worker_listeners
                config["rules"] = ["MATCH,DIRECT"]

            yaml = ruamel.yaml.YAML()
            with open(config_path, "w", encoding="utf-8") as f:
                yaml.dump(config, f)

            popen_kwargs: Dict[str, Any] = {
                "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL,
            }
            # 在 Linux / Docker (OpenWrt OpenClash host 模式) 下以 GID 65534 (nogroup) 启动 Mihomo，
            # 命中 OpenClash iptables 规则 `owner GID match 65534 -> RETURN`，使测速流量 100% 绕过 OpenClash 直连出网，
            # 避免测速套娃打瘫路由器或让大陆不可达节点经代理假通过（可通过环境变量 MIHOMO_BYPASS_GID=0 关闭）
            if os.name != "nt" and hasattr(os, "geteuid") and os.geteuid() == 0:
                bypass_gid_raw = os.environ.get("MIHOMO_BYPASS_GID", "65534").strip()
                if bypass_gid_raw.isdigit() and int(bypass_gid_raw) > 0:
                    popen_kwargs["group"] = int(bypass_gid_raw)
                    popen_kwargs["extra_groups"] = []

            try:
                self.proc = subprocess.Popen(
                    [str(MIHOMO_PATH), "-f", config_path, "-d", self.temp_dir],
                    **popen_kwargs
                )
            except PermissionError:
                popen_kwargs.pop("group", None)
                popen_kwargs.pop("extra_groups", None)
                self.proc = subprocess.Popen(
                    [str(MIHOMO_PATH), "-f", config_path, "-d", self.temp_dir],
                    **popen_kwargs
                )

            # 等待核心就绪 (trust_env=False 免疫本机系统代理劫持 127.0.0.1)
            ready = False
            api_base = f"http://127.0.0.1:{self.ext_port}"
            async with httpx.AsyncClient(timeout=0.35, trust_env=False) as client:
                for _ in range(35):
                    await asyncio.sleep(0.08)
                    try:
                        r = await client.get(f"{api_base}/version")
                        if r.status_code == 200:
                            ready = True
                            break
                    except Exception:
                        pass

            if not ready:
                self.stop()
                return False

            # 若启用了母本跳板组 RELAY_AUTO，立刻预热选出最快存活跳板节点，避免首个落地节点踩到失效跳板
            if valid_relays:
                try:
                    async with httpx.AsyncClient(timeout=3.5, trust_env=False) as wclient:
                        await wclient.get(
                            f"{api_base}/group/RELAY_AUTO/delay",
                            params={"url": DEFAULT_TEST_URL, "timeout": 2500}
                        )
                except Exception:
                    pass

            self.last_active = time.time()
            return True

    async def test_delays(
        self,
        test_url: str = DEFAULT_TEST_URL,
        timeout: float = 3.5,
        concurrency: int = 10,
        filter_dead: bool = True,
        on_progress: Optional[Any] = None,
        cancel_event: Optional[asyncio.Event] = None,
        skip_types: Optional[set] = None
    ) -> List[Dict[str, Any]]:
        """
        并发进行延迟检测，支持过滤死节点或保留标记为超时，支持实时进度回调与中途跳过测速
        """
        if not self.is_alive():
            return []

        self.last_active = time.time()
        api_base = f"http://127.0.0.1:{self.ext_port}"
        sem = asyncio.Semaphore(concurrency)
        # 对重型隧道协议 (MASQUE / OpenVPN / WireGuard) 限制为 2 并发 + 错峰间隔，
        # 避免短时间内向光猫/主路由与运营商出口猛冲几十路 UDP/VPN 握手导致宽带瞬时限流或断流
        heavy_sem = asyncio.Semaphore(2)
        heavy_types = {"masque", "openvpn", "wireguard"}
        timeout_ms = int(timeout * 1000)

        # 过滤掉需要默认跳过批量测速的协议（如 masque，避免几十路 UDP/QUIC 冲垮光猫/宽带；单点点击时仍可按需测速）
        skip_type_set = {str(x).strip().lower() for x in (skip_types or set())}
        active_proxy_keys = []
        skipped_nodes: List[Dict[str, Any]] = []
        for k in self.proxy_keys:
            orig_n = self.node_mapping.get(k)
            p_t = str((orig_n or {}).get("type", "")).strip().lower()
            if skip_type_set and p_t in skip_type_set:
                if orig_n is not None:
                    orig_n["delay"] = -2
                    orig_n["proxy_key"] = k
                    skipped_nodes.append(orig_n)
            else:
                active_proxy_keys.append(k)

        total_proxies = len(active_proxy_keys)
        completed_count = 0
        alive_count = 0

        # 复用单个 AsyncClient 且强制 trust_env=False，杜绝 Windows 系统代理劫持与重复创建开销
        async with httpx.AsyncClient(
            timeout=timeout + 1.2,
            trust_env=False,
            limits=httpx.Limits(max_connections=max(64, concurrency * 2), max_keepalive_connections=concurrency)
        ) as client:
            async def check_delay(key: str):
                nonlocal completed_count, alive_count
                if cancel_event and cancel_event.is_set():
                    return None
                res_node = None
                orig_node = self.node_mapping.get(key)
                p_type = str((orig_node or {}).get("type", "")).strip().lower()
                active_sem = heavy_sem if p_type in heavy_types else sem
                async with active_sem:
                    if cancel_event and cancel_event.is_set():
                        return None
                    if orig_node:
                        node_timeout_ms = max(timeout_ms, 5000) if orig_node.get("dialer-proxy") else timeout_ms
                        try:
                            res = await client.get(
                                f"{api_base}/proxies/{key}/delay",
                                params={"url": test_url, "timeout": node_timeout_ms},
                                timeout=(node_timeout_ms / 1000.0) + 1.2
                            )
                            if res.status_code == 200:
                                data = res.json()
                                d = data.get("delay", -1)
                                if d and d > 0:
                                    orig_node["delay"] = d
                                    orig_node["proxy_key"] = key
                                    res_node = orig_node
                        except asyncio.CancelledError:
                            raise
                        except Exception:
                            pass
                        if cancel_event and cancel_event.is_set():
                            return res_node
                        if not res_node:
                            orig_node["delay"] = -1
                            orig_node["proxy_key"] = key
                            if not filter_dead:
                                res_node = orig_node
                        if p_type in heavy_types:
                            await asyncio.sleep(0.18)

                completed_count += 1
                if res_node is not None and res_node.get("delay", -1) > 0:
                    alive_count += 1

                if on_progress:
                    try:
                        await on_progress(completed_count, total_proxies, alive_count)
                    except Exception:
                        pass

                return res_node

            async def run_batch(batch_keys: List[str]) -> List[Any]:
                if not batch_keys:
                    return []
                tasks = [asyncio.create_task(check_delay(k)) for k in batch_keys]
                if cancel_event is not None:
                    gather_fut = asyncio.gather(*tasks, return_exceptions=True)
                    cancel_task = asyncio.create_task(cancel_event.wait())
                    done, _ = await asyncio.wait(
                        {gather_fut, cancel_task},
                        return_when=asyncio.FIRST_COMPLETED
                    )
                    if cancel_task in done and not gather_fut.done():
                        for t in tasks:
                            if not t.done():
                                t.cancel()
                        await asyncio.gather(*tasks, return_exceptions=True)
                    else:
                        cancel_task.cancel()
                        try:
                            await cancel_task
                        except asyncio.CancelledError:
                            pass
                    return [
                        t.result() for t in tasks
                        if t.done() and not t.cancelled() and not t.exception()
                    ]
                return await asyncio.gather(*tasks)

            # 分两阶段执行：先测完所有链式落地节点，再测普通/前置节点（防止前置大批量 UDP 先把上游宽带冲爆导致后面的落地节点测不出）
            landing_batch = [
                k for k in active_proxy_keys
                if self.node_mapping.get(k, {}).get("dialer-proxy")
            ]
            other_batch = [
                k for k in active_proxy_keys
                if not self.node_mapping.get(k, {}).get("dialer-proxy")
            ]
            results: List[Any] = []
            if landing_batch:
                results.extend(await run_batch(landing_batch))
            if other_batch and not (cancel_event and cancel_event.is_set()):
                results.extend(await run_batch(other_batch))

        alive = [r for r in results if r is not None]
        if not filter_dead and skipped_nodes:
            alive.extend(skipped_nodes)
        if not filter_dead and self.pruned_nodes:
            alive.extend(self.pruned_nodes)
        # 存活节点按延迟升序排列，超时节点(-1)排在最后
        alive.sort(key=lambda x: (1 if x.get("delay", -1) <= 0 else 0, x.get("delay", 99999)))
        return alive

    async def detect_real_countries(
        self,
        keys: List[str],
        timeout: float = 2.5,
        on_progress: Optional[Any] = None
    ) -> Dict[str, Tuple[str, str]]:
        """
        多源并发实测节点真实出口 IP 与落地国家代码（参考 ipkk.com 出口 IP + 集中 GeoIP 原理）：
        - 普通节点：优先 Cloudflare Trace (零限流、极速)，失败后自动回退 ip-api.com 与 AWS checkip
        - Cloudflare Workers / WS 节点：自动跳过会拦截回连的 Cloudflare 域名，直连 ip-api.com / AWS checkip / ipinfo.io
        - 仅拿到出口 IP 的节点：统一汇总后通过一次 ip-api.com/batch 集中反查国家，避免限流并实现高命中率
        """
        import json as _json

        if not self.is_alive() or not keys or not self.worker_ports:
            return {}

        self.last_active = time.time()
        api_base = f"http://127.0.0.1:{self.ext_port}"
        total = len(keys)
        completed = 0
        detected: Dict[str, Tuple[str, str]] = {}
        pending_ip_lookup: List[Tuple[str, str]] = []  # [(key, exit_ip), ...]

        worker_queue: asyncio.Queue = asyncio.Queue()
        for i in range(len(self.worker_ports)):
            worker_queue.put_nowait(i)

        def is_likely_cf_node(node: Optional[Dict[str, Any]]) -> bool:
            if not isinstance(node, dict):
                return False
            ptype = str(node.get("type") or "").strip().lower()
            # Cloudflare WARP / MASQUE 属于完整 L3 隧道，可直接访问 cp.cloudflare.com/cdn-cgi/trace 获取真实接入机房 (colo)
            if ptype in ("masque", "wireguard"):
                return False
            net = str(node.get("network") or "").strip().lower()
            name = str(node.get("name") or "").strip().lower()
            src = str(node.get("sub_source") or "").strip().lower()
            if "cloudflare" in src or "cf" in name or net == "ws":
                return True
            return False

        async def raw_http_get(port: int, host: str, path: str, stop_marker: Optional[bytes] = None, req_timeout: float = 2.2) -> str:
            payload = (
                f"GET http://{host}{path} HTTP/1.1\r\n"
                f"Host: {host}\r\n"
                f"User-Agent: curl/8.0\r\n"
                f"Accept: */*\r\n"
                f"Connection: close\r\n\r\n"
            ).encode("utf-8")
            writer = None
            try:
                async def _do():
                    nonlocal writer
                    reader, writer = await asyncio.open_connection("127.0.0.1", port)
                    writer.write(payload)
                    await writer.drain()
                    chunks = []
                    total_bytes = 0
                    while total_bytes < 8192:
                        chunk = await reader.read(2048)
                        if not chunk:
                            break
                        chunks.append(chunk)
                        total_bytes += len(chunk)
                        if stop_marker and stop_marker in b"".join(chunks):
                            break
                    return b"".join(chunks).decode("utf-8", errors="ignore")

                raw_text = await asyncio.wait_for(_do(), timeout=req_timeout)
                return raw_text.split("\r\n\r\n", 1)[-1].strip() if "\r\n\r\n" in raw_text else ""
            except Exception:
                return ""
            finally:
                if writer is not None:
                    try:
                        writer.close()
                    except Exception:
                        pass

        async def try_cf_trace(port: int, t: float, is_warp_node: bool = False) -> Tuple[str, str]:
            body = await raw_http_get(port, "cp.cloudflare.com", "/cdn-cgi/trace", b"\nloc=", t)
            if not body:
                return "", ""
            loc_code, exit_ip, colo_code, warp_state = "", "", "", ""
            for line in body.splitlines():
                if line.startswith("loc="):
                    val = line[4:].strip().upper()
                    if len(val) == 2 and val.isalpha() and val not in ("XX", "T1"):
                        loc_code = val
                elif line.startswith("ip="):
                    exit_ip = line[3:].strip()
                elif line.startswith("colo="):
                    colo_code = line[5:].strip().upper()
                elif line.startswith("warp="):
                    warp_state = line[5:].strip().lower()

            # 对 Cloudflare WARP / MASQUE 节点，loc= 会被 CF 按用户归属地伪装为 CN，
            # 优先使用实际接入边缘机房代码 (colo) 映射出真实落地国家
            is_warp = (
                is_warp_node
                or warp_state in ("on", "plus")
                or exit_ip.startswith("104.28.")
                or exit_ip.lower().startswith("2a09:bac")
            )
            if is_warp and colo_code and colo_code in CF_COLO_COUNTRY_MAP:
                loc_code = CF_COLO_COUNTRY_MAP[colo_code]

            return loc_code, exit_ip

        async def try_ip_api(port: int, t: float) -> Tuple[str, str]:
            body = await raw_http_get(port, "ip-api.com", "/json/?fields=status,countryCode,query", None, t)
            if not body or "{" not in body:
                return "", ""
            try:
                # 兼容 chunked 编码，提取 JSON 对象部分
                start = body.find("{")
                end = body.rfind("}")
                if start == -1 or end == -1 or end <= start:
                    return "", ""
                j = _json.loads(body[start:end + 1])
                if j.get("status") == "success":
                    cc = str(j.get("countryCode") or "").strip().upper()
                    ip = str(j.get("query") or "").strip()
                    if len(cc) == 2 and cc.isalpha():
                        return cc, ip
            except Exception:
                pass
            return "", ""

        async def try_aws_checkip(port: int, t: float) -> Tuple[str, str]:
            body = await raw_http_get(port, "checkip.amazonaws.com", "/", None, t)
            if not body:
                return "", ""
            for line in body.splitlines():
                cand = line.strip()
                if is_ip_address(cand) or (":" in cand and len(cand) <= 45):
                    return "", cand
            return "", ""

        async def try_ipinfo(port: int, t: float) -> Tuple[str, str]:
            body = await raw_http_get(port, "ipinfo.io", "/json", None, t)
            if not body or "{" not in body:
                return "", ""
            try:
                start = body.find("{")
                end = body.rfind("}")
                if start == -1 or end == -1 or end <= start:
                    return "", ""
                j = _json.loads(body[start:end + 1])
                cc = str(j.get("country") or "").strip().upper()
                ip = str(j.get("ip") or "").strip()
                if len(cc) == 2 and cc.isalpha():
                    return cc, ip
            except Exception:
                pass
            return "", ""

        async with httpx.AsyncClient(
            timeout=1.5,
            trust_env=False,
            limits=httpx.Limits(max_connections=64, max_keepalive_connections=32)
        ) as ctrl_client:
            async def probe_one(key: str):
                nonlocal completed
                worker_idx = await worker_queue.get()
                w_port = self.worker_ports[worker_idx]
                grp_name = f"GEO_W_{worker_idx}"
                loc_code = ""
                exit_ip = ""
                orig_node = self.node_mapping.get(key)
                cf_mode = is_likely_cf_node(orig_node)

                try:
                    r_sw = await ctrl_client.put(
                        f"{api_base}/proxies/{grp_name}",
                        json={"name": key}
                    )
                    if r_sw.status_code in (200, 204):
                        t_main = max(2.5, min(timeout, 4.5))
                        t_fb = max(2.0, min(timeout, 3.5))
                        if cf_mode:
                            # Cloudflare Workers / WS 节点无法回连 cp.cloudflare.com，直连非 CF 多源
                            loc_code, exit_ip = await try_ip_api(w_port, t_main)
                            if not loc_code:
                                _, ip2 = await try_aws_checkip(w_port, t_fb)
                                if ip2:
                                    exit_ip = ip2
                            if not loc_code and not exit_ip:
                                loc_code, exit_ip = await try_ipinfo(w_port, t_fb)
                        else:
                            # 普通节点及 WARP/MASQUE 优先走零限流的 Cloudflare Trace，失败自动回退非 CF 源
                            is_warp_node = isinstance(orig_node, dict) and str(orig_node.get("type") or "").strip().lower() in ("masque", "wireguard")
                            loc_code, exit_ip = await try_cf_trace(w_port, t_main, is_warp_node=is_warp_node)
                            if not loc_code:
                                loc_code, ip2 = await try_ip_api(w_port, t_fb)
                                if ip2:
                                    exit_ip = ip2
                            if not loc_code and not exit_ip:
                                _, ip3 = await try_aws_checkip(w_port, t_fb)
                                if ip3:
                                    exit_ip = ip3
                except Exception:
                    pass
                finally:
                    worker_queue.put_nowait(worker_idx)

                if orig_node is not None:
                    if loc_code:
                        orig_node["real_country_code"] = loc_code
                        if exit_ip:
                            orig_node["real_ip"] = exit_ip
                        detected[key] = (loc_code, exit_ip)
                    elif exit_ip:
                        orig_node["real_ip"] = exit_ip
                        pending_ip_lookup.append((key, exit_ip))

                completed += 1
                if on_progress:
                    try:
                        await on_progress(completed, total)
                    except Exception:
                        pass

            await asyncio.gather(*(probe_one(k) for k in keys))

        # 对仅拿到出口 IP（如来自 AWS checkip）的节点，集中一次性批量反查国家代码
        if pending_ip_lookup:
            unique_ips = list(dict.fromkeys(ip for _, ip in pending_ip_lookup))[:100]
            ip_to_cc: Dict[str, str] = {}
            try:
                async with httpx.AsyncClient(timeout=4.0, trust_env=False) as batch_client:
                    resp = await batch_client.post(
                        "http://ip-api.com/batch",
                        json=[{"query": ip, "fields": "status,countryCode,query"} for ip in unique_ips]
                    )
                    if resp.status_code == 200:
                        for item in resp.json():
                            if item.get("status") == "success":
                                cc = str(item.get("countryCode") or "").strip().upper()
                                qip = str(item.get("query") or "").strip()
                                if len(cc) == 2 and cc.isalpha() and qip:
                                    ip_to_cc[qip] = cc
            except Exception:
                pass

            for key, exit_ip in pending_ip_lookup:
                cc = ip_to_cc.get(exit_ip, "")
                if cc:
                    orig_node = self.node_mapping.get(key)
                    if orig_node is not None:
                        orig_node["real_country_code"] = cc
                        orig_node["real_ip"] = exit_ip
                    detected[key] = (cc, exit_ip)

        return detected


# 全局内核测试会话单例
session_manager = MihomoSession()


async def test_and_filter_nodes(
    nodes: List[Dict[str, Any]],
    test_url: str = DEFAULT_TEST_URL,
    concurrency: int = 10,
    timeout: float = 3.5,
    filter_dead: bool = True,
    on_progress: Optional[Any] = None,
    detect_country: bool = False,
    on_geo_progress: Optional[Any] = None,
    cancel_event: Optional[asyncio.Event] = None,
    relay_proxies: Optional[List[Dict[str, Any]]] = None,
    skip_types: Optional[set] = None
) -> List[Dict[str, Any]]:
    """
    使用内置 Mihomo 官方内核执行真实延迟测试（Unified Delay 统一真实 RTT 延迟算法）。
    剔除本地至节点握手协议差异干扰，精确测量首字节真实响应时延 (TTFB / RTT)，支持死节点精准过滤。
    支持实时进度回调、中途跳过测速，以及为链式落地节点自动注入母本跳板组测速。
    """
    if not nodes:
        return []

    if cancel_event and cancel_event.is_set():
        return []

    if MIHOMO_PATH.exists():
        started = await session_manager.start(
            nodes,
            geo_workers=10 if detect_country else 0,
            relay_proxies=relay_proxies
        )
        if started:
            try:
                if cancel_event and cancel_event.is_set():
                    return []
                alive = await session_manager.test_delays(
                    test_url=test_url,
                    timeout=timeout,
                    concurrency=concurrency,
                    filter_dead=filter_dead,
                    on_progress=on_progress,
                    cancel_event=cancel_event,
                    skip_types=skip_types
                )
                if detect_country:
                    alive_keys = [
                        n.get("proxy_key")
                        for n in alive
                        if n.get("delay", -1) > 0 and n.get("proxy_key")
                    ]
                    if alive_keys:
                        await session_manager.detect_real_countries(
                            alive_keys,
                            timeout=2.5,
                            on_progress=on_geo_progress
                        )
                return alive
            finally:
                session_manager.stop()

    # 回退备用：若无内核，标记为未测试
    alive = []
    for n in nodes:
        if not is_ad_or_fake_node(n):
            n["delay"] = -1
            alive.append(n)
    return alive


async def probe_nodes_real_countries(
    nodes: List[Dict[str, Any]],
    timeout: float = 2.5,
    geo_workers: int = 10,
    on_progress: Optional[Any] = None
) -> List[Dict[str, Any]]:
    """
    独立按需探测节点真实落地国家与出口 IP（不阻塞订阅提取流程）。
    """
    if not nodes or not MIHOMO_PATH.exists():
        return nodes

    probe_session = MihomoSession()
    started = await probe_session.start(nodes, geo_workers=geo_workers)
    if not started:
        return nodes

    try:
        await probe_session.detect_real_countries(
            list(probe_session.proxy_keys),
            timeout=timeout,
            on_progress=on_progress
        )
    finally:
        probe_session.stop()

    return nodes


# 兼容别名
test_and_filter_nodes_session = test_and_filter_nodes


def stop_mihomo_session():
    """
    停止内核会话
    """
    session_manager.stop()
