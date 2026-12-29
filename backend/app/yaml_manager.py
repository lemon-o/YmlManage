import os
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from ruamel.yaml import YAML
from ruamel.yaml.compat import StringIO

from .config import PROFILES_DIR, BACKUPS_DIR, DEFAULT_TEST_URL, MAX_BACKUPS_PER_PROFILE


def get_yaml_instance() -> YAML:
    """获取配置好的 ruamel.yaml 实例，保留注释和格式"""
    yaml = YAML(typ="rt")
    yaml.preserve_quotes = True
    yaml.indent(mapping=2, sequence=4, offset=2)
    yaml.width = 4096
    return yaml


class YamlManager:
    """管理母本 YAML 文件的解析、备份与无损写入"""

    @staticmethod
    def get_profile_path(profile_name: str) -> Path:
        """规范化母本文件名并返回绝对路径"""
        clean_name = profile_name.strip()
        if not clean_name.endswith((".yaml", ".yml")):
            clean_name += ".yaml"
        return PROFILES_DIR / clean_name

    @classmethod
    def list_profiles(cls) -> List[Dict[str, Any]]:
        """列出所有母本文件及基础元数据"""
        profiles = []
        if not PROFILES_DIR.exists():
            return profiles

        for file_path in PROFILES_DIR.glob("*.*"):
            if file_path.suffix.lower() in [".yaml", ".yml"]:
                # 【母本模板.yaml】仅供【基于模板创建】使用，不展示在母本列表中
                if file_path.stem in ["母本模板", "template"]:
                    continue
                stat = file_path.stat()
                summary = cls.get_profile_summary(file_path.name)
                profiles.append({
                    "name": file_path.name,
                    "stem": file_path.stem,
                    "size": stat.st_size,
                    "updated_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    "proxy_count": summary["proxy_count"],
                    "group_count": summary["group_count"],
                    "backup_count": len(cls.list_backups(file_path.name)),
                    "test_url": summary.get("test_url", DEFAULT_TEST_URL)
                })
        
        # 按修改时间倒序排列
        profiles.sort(key=lambda x: x["updated_at"], reverse=True)
        return profiles

    @staticmethod
    def get_node_identity(p: Dict[str, Any]) -> str:
        """
        提取不变的节点信息元素生成唯一特征标识（协议 + 服务器地址 + 端口 + 凭证）
        用于判断节点是否已导入/已存在，不受节点名称重命名或国旗格式化影响
        """
        if not isinstance(p, dict):
            return ""
        if "raw" in p and isinstance(p["raw"], dict):
            raw = p["raw"]
        else:
            raw = p

        ptype = str(raw.get("type") or p.get("type") or "").strip().lower()
        server = str(raw.get("server") or p.get("server") or "").strip().lower()
        if server.startswith("[") and server.endswith("]"):
            server = server[1:-1]
        port = str(raw.get("ports") or p.get("ports") or raw.get("port") or p.get("port") or "").strip()
        if not server or not port:
            return ""

        cred = str(
            raw.get("uuid") or p.get("uuid") or 
            raw.get("password") or p.get("password") or 
            raw.get("auth_str") or p.get("auth_str") or 
            raw.get("auth") or p.get("auth") or 
            raw.get("public-key") or p.get("public-key") or 
            ""
        ).strip().lower()
        
        if cred:
            return f"{ptype}://{server}:{port}@{cred}"
        return f"{ptype}://{server}:{port}"

    @staticmethod
    def strip_subscription_user_info(name: str) -> str:
        """
        排除节点名称末尾附带的订阅用户信息（流量统计、到期时间、3x-ui / x-ui 客户端邮箱/哈希等）
        例如:
        "US 美国 俄勒冈GC1-gp0o21t2ly|📊 195.00GB" -> "US 美国 俄勒冈GC1"
        "HK 中国 香港-BGP-YC|📊 100.00GB" -> "HK 中国 香港-BGP-YC"
        """
        if not name:
            return ""
        cleaned = str(name).strip()

        # 1. 先移除用各种括号包裹的流量/统计信息，如 [剩余流量: 100G], (📊 195.00GB), 【到期: 2026-12-31】
        bracket_traffic = re.compile(
            r'[\s]*[\[(（【][^\])）】]*(?:[📊⏳📉📈🏷️📅🗓️⏰⌛]|剩余|流量|到期|重置|过期|\d+(?:\.\d+)?\s*(?:[KMGTP]?B|[GMKT])\b)[^\])）】]*[\])）】]\s*$',
            re.IGNORECASE
        )
        cleaned = bracket_traffic.sub('', cleaned).strip()

        # 2. 移除以 | 或 ｜ 分隔的流量、到期时间、剩余时间等统计信息
        # 例如: '|📊 195.00GB', '|📊195GB|⏳30D', '| 剩余流量: 195G', '| 2026-11-03'
        traffic_pattern = re.compile(
            r'[\s]*[|｜][\s]*(?:[📊⏳📉📈🏷️📅🗓️⏰⌛]|剩余|流量|到期|重置|过期|\d+(?:\.\d+)?\s*(?:[KMGTP]?B|[GMKT])\b).*$',
            re.IGNORECASE
        )
        cleaned = traffic_pattern.sub('', cleaned).strip()

        # 也处理不带竖线但以空格/短横线结尾的明确流量单位: 如 ' - 195.00GB', ' 📊 195GB'
        dash_traffic = re.compile(
            r'[\s]+(?:[📊⏳]|(?:[-—]\s*)?\d+(?:\.\d+)?\s*(?:[KMGTP]?B)\b).*$',
            re.IGNORECASE
        )
        cleaned = dash_traffic.sub('', cleaned).strip()

        # 3. 移除末尾附带的订阅用户账号 / 客户端 Email / 随机哈希标识
        # 明确的邮箱后缀: -user@domain.com, @user@domain.com
        email_pattern = re.compile(r'[-_@\s]+[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')
        cleaned = email_pattern.sub('', cleaned).strip()

        # @用户标识: @gp0o21t2ly, @username
        at_user_pattern = re.compile(r'@+[a-zA-Z0-9_.-]+$')
        cleaned = at_user_pattern.sub('', cleaned).strip()

        # 3x-ui 随机生成的 8-16 位字母+数字客户端哈希 (如 -gp0o21t2ly, -sddakiwz)
        def is_user_hash_suffix(s: str) -> bool:
            m = re.search(r'[-_]([a-z0-9]{6,24})$', s, re.IGNORECASE)
            if not m:
                return False
            tail = m.group(1)
            if tail.isdigit():
                return False
            has_alpha = any(c.isalpha() for c in tail)
            has_digit = any(c.isdigit() for c in tail)
            if len(tail) >= 8:
                return True
            if len(tail) >= 6 and has_alpha and has_digit:
                return True
            return False

        if is_user_hash_suffix(cleaned):
            cleaned = re.sub(r'[-_][a-z0-9]{6,24}$', '', cleaned, flags=re.IGNORECASE).strip()

        return cleaned

    @classmethod
    def get_profile_summary(cls, profile_name: str) -> Dict[str, Any]:
        """快速提取母本的节点数、策略组列表以及测速与测延迟接口"""
        path = cls.get_profile_path(profile_name)
        if not path.exists():
            return {
                "proxy_count": 0,
                "group_count": 0,
                "groups": [],
                "proxy_names": [],
                "proxy_identities": [],
                "test_url": DEFAULT_TEST_URL
            }

        try:
            yaml = get_yaml_instance()
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.load(f) or {}

            proxies = data.get("proxies") or []
            proxy_groups = data.get("proxy-groups") or []

            proxy_names = []
            proxy_identities = []
            for p in proxies:
                if isinstance(p, dict):
                    if "name" in p:
                        proxy_names.append(str(p["name"]))
                    ident = cls.get_node_identity(p)
                    if ident:
                        proxy_identities.append(ident)

            groups = []
            current_test_url = None

            for g in proxy_groups:
                if isinstance(g, dict) and "name" in g:
                    grp_type = str(g.get("type", "select"))
                    group_item: Dict[str, Any] = {
                        "name": str(g.get("name")),
                        "type": grp_type,
                        "proxies": [str(x) for x in (g.get("proxies") or [])]
                    }
                    if "url" in g and g["url"]:
                        group_item["url"] = str(g["url"])
                        if not current_test_url and grp_type in ["url-test", "fallback", "load-balance"]:
                            current_test_url = str(g["url"])
                    groups.append(group_item)

            # 如果未在策略组中找到 url，再检查 health-check
            if not current_test_url:
                providers = data.get("proxy-providers") or {}
                if isinstance(providers, dict):
                    for _, pvd in providers.items():
                        if isinstance(pvd, dict) and "health-check" in pvd:
                            hc = pvd["health-check"]
                            if isinstance(hc, dict) and "url" in hc:
                                current_test_url = str(hc["url"])
                                break

            return {
                "proxy_count": len(proxy_names),
                "group_count": len(groups),
                "groups": groups,
                "proxy_names": proxy_names,
                "proxy_identities": proxy_identities,
                "test_url": current_test_url or DEFAULT_TEST_URL
            }
        except Exception as e:
            return {
                "proxy_count": 0,
                "group_count": 0,
                "groups": [],
                "proxy_names": [],
                "proxy_identities": [],
                "test_url": DEFAULT_TEST_URL,
                "error": str(e)
            }

    @classmethod
    def update_profile_test_urls(
        cls,
        profile_name: str,
        new_test_url: str = DEFAULT_TEST_URL
    ) -> Dict[str, Any]:
        """
        核心方法：将母本中所有 url-test、fallback、load-balance 策略组
        及 health-check 中的测速与测延迟接口统一替换为国内直连接口
        """
        path = cls.get_profile_path(profile_name)
        if not path.exists():
            raise FileNotFoundError(f"母本 {profile_name} 不存在")

        clean_url = new_test_url.strip() or DEFAULT_TEST_URL

        yaml = get_yaml_instance()
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.load(f) or {}

        updated_groups = []

        # 1. 策略组 proxy-groups
        proxy_groups = data.get("proxy-groups") or []
        for g in proxy_groups:
            if isinstance(g, dict):
                g_type = str(g.get("type", "")).lower()
                # url-test、fallback、load-balance 或者显式配置了 url 的策略组
                if g_type in ["url-test", "fallback", "load-balance"] or "url" in g:
                    g["url"] = clean_url
                    updated_groups.append(str(g.get("name", "未命名策略组")))

        # 2. 节点提供商 proxy-providers (如有)
        updated_providers = []
        providers = data.get("proxy-providers") or {}
        if isinstance(providers, dict):
            for p_name, p_data in providers.items():
                if isinstance(p_data, dict) and "health-check" in p_data:
                    hc = p_data["health-check"]
                    if isinstance(hc, dict):
                        hc["url"] = clean_url
                        updated_providers.append(str(p_name))

        # 确保母本开启真实延迟测试 (Unified Delay) 与 TCP 并发连接
        if "unified-delay" not in data:
            data["unified-delay"] = True
        if "tcp-concurrent" not in data:
            data["tcp-concurrent"] = True

        # 3. 创建自动备份并保存
        backup_file = cls.create_backup(profile_name)
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(data, f)

        return {
            "success": True,
            "profile_name": path.name,
            "test_url": clean_url,
            "backup_file": backup_file,
            "updated_groups": updated_groups,
            "updated_providers": updated_providers,
            "updated_count": len(updated_groups) + len(updated_providers)
        }

    @classmethod
    def _rotate_backups(cls, stem: str, max_keep: int = MAX_BACKUPS_PER_PROFILE) -> None:
        """自动轮换清理历史快照，只保留最新的 max_keep 份（默认 20 份）"""
        if not BACKUPS_DIR.exists() or max_keep <= 0:
            return

        prefix = f"{stem}_"
        backup_files = list(BACKUPS_DIR.glob(f"{prefix}*.bak"))
        if len(backup_files) <= max_keep:
            return

        # 按最后修改时间倒序（最新的排在前）
        backup_files.sort(key=lambda f: f.stat().st_mtime, reverse=True)

        # 超过限制的旧快照执行清理
        files_to_remove = backup_files[max_keep:]
        for old_f in files_to_remove:
            try:
                old_f.unlink()
            except Exception:
                pass

    @classmethod
    def create_backup(cls, profile_name: str) -> Optional[str]:
        """创建时间戳备份，并自动清理超出数量限制的旧备份（最多保留最新 20 份）"""
        path = cls.get_profile_path(profile_name)
        if not path.exists():
            return None

        BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"{path.stem}_{timestamp}.bak"
        backup_path = BACKUPS_DIR / backup_filename

        shutil.copy2(path, backup_path)

        # 触发配额轮换清理，严格限制保留最新的 20 份快照
        cls._rotate_backups(path.stem, max_keep=MAX_BACKUPS_PER_PROFILE)

        return backup_filename

    @classmethod
    def list_backups(cls, profile_name: str) -> List[Dict[str, Any]]:
        """获取指定母本的所有历史备份（按配额限制最多返回/保留最新 20 份）"""
        stem = Path(profile_name).stem
        cls._rotate_backups(stem, max_keep=MAX_BACKUPS_PER_PROFILE)
        backups = []
        if not BACKUPS_DIR.exists():
            return backups

        prefix = f"{stem}_"
        for f in BACKUPS_DIR.glob(f"{prefix}*.bak"):
            stat = f.stat()
            backups.append({
                "filename": f.name,
                "size": stat.st_size,
                "created_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            })

        backups.sort(key=lambda x: x["created_at"], reverse=True)
        return backups

    @classmethod
    def restore_backup(cls, profile_name: str, backup_filename: str) -> bool:
        """从备份恢复母本"""
        profile_path = cls.get_profile_path(profile_name)
        backup_path = BACKUPS_DIR / backup_filename

        if not backup_path.exists():
            raise FileNotFoundError(f"备份文件 {backup_filename} 不存在")

        # 恢复前给当前状态也做个快照保护
        if profile_path.exists():
            cls.create_backup(profile_name)

        shutil.copy2(backup_path, profile_path)
        return True

    @classmethod
    def delete_backup(cls, profile_name: str, backup_filename: str) -> bool:
        """删除指定的快照备份文件"""
        clean_name = Path(backup_filename).name
        backup_path = BACKUPS_DIR / clean_name
        if not backup_path.exists():
            raise FileNotFoundError(f"备份文件 {clean_name} 不存在")
        if not backup_path.resolve().is_relative_to(BACKUPS_DIR.resolve()):
            raise ValueError("非法路径访问")
        backup_path.unlink()
        return True

    @classmethod
    def save_raw_yaml(cls, profile_name: str, content: str) -> None:
        """直接保存 YAML 文本（带格式校验与备份）"""
        yaml = get_yaml_instance()
        # 语法测试
        yaml.load(content)

        profile_path = cls.get_profile_path(profile_name)
        if profile_path.exists():
            cls.create_backup(profile_name)

        with open(profile_path, "w", encoding="utf-8") as f:
            f.write(content)

    @classmethod
    def get_raw_yaml(cls, profile_name: str) -> str:
        """获取原始 YAML 文本内容"""
        profile_path = cls.get_profile_path(profile_name)
        if not profile_path.exists():
            raise FileNotFoundError(f"母本文件 {profile_name} 不存在")
        with open(profile_path, "r", encoding="utf-8") as f:
            return f.read()

    @classmethod
    def delete_profile(cls, profile_name: str) -> bool:
        """删除指定母本"""
        path = cls.get_profile_path(profile_name)
        if path.exists():
            path.unlink()
            return True
        return False

    @classmethod
    def inject_nodes(
        cls,
        profile_name: str,
        nodes_to_import: List[Dict[str, Any]],
        target_group_names: List[str],
        overwrite: bool = True
    ) -> Dict[str, Any]:
        """
        核心方法：向母本注入节点并加入用户选定的策略组
        """
        path = cls.get_profile_path(profile_name)
        if not path.exists():
            raise FileNotFoundError(f"母本 {profile_name} 不存在")

        yaml = get_yaml_instance()
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.load(f) or {}

        # 1. 确保 proxies 字段存在
        if "proxies" not in data or data["proxies"] is None:
            data["proxies"] = []

        existing_proxies = data["proxies"]
        # 建立现存节点名字与不变特征标识 -> 下标映射
        existing_names_map = {}
        existing_ident_map = {}
        for idx, p in enumerate(existing_proxies):
            if isinstance(p, dict):
                if "name" in p:
                    existing_names_map[str(p["name"])] = idx
                ident = cls.get_node_identity(p)
                if ident:
                    existing_ident_map[ident] = idx

        added_count = 0
        updated_count = 0
        skipped_count = 0
        imported_node_names = []
        normal_node_names = []
        landing_node_names = []

        # 2. 注入节点到 proxies 列表（区分普通节点与带 dialer-proxy 的链式落地节点）
        for node in nodes_to_import:
            if not isinstance(node, dict) or "name" not in node:
                continue

            node_name = cls.strip_subscription_user_info(str(node["name"]))
            node["name"] = node_name
            imported_node_names.append(node_name)

            is_landing = bool(node.get("dialer-proxy") and str(node.get("dialer-proxy")).strip())
            if is_landing:
                landing_node_names.append(node_name)
            else:
                normal_node_names.append(node_name)

            node_ident = cls.get_node_identity(node)

            # 优先根据不变的特征标识匹配，其次根据名称匹配
            target_idx = None
            if node_ident and node_ident in existing_ident_map:
                target_idx = existing_ident_map[node_ident]
            elif node_name in existing_names_map:
                target_idx = existing_names_map[node_name]

            if target_idx is not None:
                if overwrite:
                    existing_proxies[target_idx] = node
                    updated_count += 1
                else:
                    skipped_count += 1
            else:
                existing_proxies.append(node)
                new_idx = len(existing_proxies) - 1
                if node_ident:
                    existing_ident_map[node_ident] = new_idx
                existing_names_map[node_name] = new_idx
                added_count += 1

        # 3. 先处理悬空 dialer-proxy（如将 🚀 节点选择 重映射到 ♻️ 自动选择），以便识别受保护的中转组
        if "proxy-groups" not in data or not isinstance(data["proxy-groups"], list):
            data["proxy-groups"] = []

        cls.sanitize_dangling_dialer_proxies(
            data.get("proxies") or [],
            data.get("proxy-groups") or []
        )

        # 收集所有落地节点引用的 dialer-proxy 中转组名（绝不能把落地节点或 🏠 住宅落地 塞回中转组，防止死循环）
        relay_group_names = set()
        landing_name_set = set(landing_node_names)
        for p in existing_proxies:
            if isinstance(p, dict) and str(p.get("name", "")) in landing_name_set:
                dp = str(p.get("dialer-proxy") or "").strip()
                if dp:
                    relay_group_names.add(dp)

        # 4. 若本次导入包含链式落地节点：自动创建或复用「🏠 住宅落地」分组收纳落地节点
        landing_group_name = None
        if landing_node_names:
            def _norm_grp(s: str) -> str:
                return re.sub(r"[^\w\u4e00-\u9fff]+", "", str(s or "")).strip().lower()

            landing_group = None
            for g in data["proxy-groups"]:
                if isinstance(g, dict) and _norm_grp(g.get("name", "")) in ("住宅落地", "落地选择", "落地节点"):
                    landing_group = g
                    landing_group_name = str(g.get("name"))
                    break

            if landing_group is None:
                landing_group_name = "🏠 住宅落地"
                landing_group = {
                    "name": landing_group_name,
                    "type": "select",
                    "proxies": []
                }
                # 优先插在自动选择/节点选择之后，方便在面板顶部一眼看到
                insert_pos = len(data["proxy-groups"])
                for idx_g, g in enumerate(data["proxy-groups"]):
                    if isinstance(g, dict) and _norm_grp(g.get("name", "")) in ("自动选择", "节点选择"):
                        insert_pos = idx_g + 1
                data["proxy-groups"].insert(insert_pos, landing_group)

            if "proxies" not in landing_group or landing_group["proxies"] is None:
                landing_group["proxies"] = []
            existing_in_landing = set(str(x) for x in landing_group["proxies"])
            for ln in landing_node_names:
                if ln not in existing_in_landing:
                    landing_group["proxies"].append(ln)
                    existing_in_landing.add(ln)

        # 5. 更新目标策略组 proxy-groups
        groups_updated = []
        if landing_group_name:
            groups_updated.append(landing_group_name)

        target_set = set(target_group_names)
        for group in data["proxy-groups"]:
            if not isinstance(group, dict):
                continue

            g_name = str(group.get("name", ""))
            g_type = str(group.get("type", "")).lower()

            # 顺便保证测速接口为国内直连接口（如果是 gstatic 或空）
            if g_type in ["url-test", "fallback", "load-balance"]:
                cur_u = str(group.get("url", ""))
                if not cur_u or "gstatic.com" in cur_u:
                    group["url"] = DEFAULT_TEST_URL

            if g_name not in target_set:
                continue

            if "proxies" not in group or group["proxies"] is None:
                group["proxies"] = []

            group_proxies = group["proxies"]
            existing_in_group = set(str(x) for x in group_proxies)
            changed = False

            # 普通节点：直接加入所选策略组
            for n_name in normal_node_names:
                if n_name not in existing_in_group:
                    group_proxies.append(n_name)
                    existing_in_group.add(n_name)
                    changed = True

            # 链式落地节点：不把单个落地节点塞进各分流组，而是把「🏠 住宅落地」追加到各 select 分流组末尾
            # 同时自动跳过 url-test/fallback/中转组（如 ♻️ 自动选择）与 🏠 住宅落地 自身，彻底杜绝自循环
            if (
                landing_group_name
                and g_name != landing_group_name
                and g_name not in relay_group_names
                and g_type not in ("url-test", "fallback", "load-balance")
            ):
                if landing_group_name not in existing_in_group:
                    group_proxies.append(landing_group_name)
                    existing_in_group.add(landing_group_name)
                    changed = True

            if changed and g_name not in groups_updated:
                groups_updated.append(g_name)

        # 6. 确保母本开启真实延迟测试 (Unified Delay) 与 TCP 并发连接
        if "unified-delay" not in data:
            data["unified-delay"] = True
        if "tcp-concurrent" not in data:
            data["tcp-concurrent"] = True

        # 7. 执行自动备份
        backup_file = cls.create_backup(profile_name)

        # 8. 无损写回文件
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(data, f)

        return {
            "success": True,
            "profile_name": path.name,
            "backup_file": backup_file,
            "added_count": added_count,
            "updated_count": updated_count,
            "skipped_count": skipped_count,
            "total_imported": len(imported_node_names),
            "groups_updated": groups_updated
        }

    @staticmethod
    def sanitize_dangling_dialer_proxies(
        proxies: List[Dict[str, Any]],
        proxy_groups: List[Dict[str, Any]]
    ) -> int:
        """
        处理悬空的 dialer-proxy 引用（常见于链式住宅落地节点，如外部订阅自带 '🚀 节点选择'）：
        1. 若目标在当前母本的 proxies / proxy-groups 中精确存在，则完整保留；
        2. 若精确名不存在，优先重映射到母本的自动测速/中转组（如 '♻️ 自动选择' 或首个 url-test 策略组），
           这样 '🔰 节点选择' 也能安全加入 '🏠 住宅落地' 而不会形成自循环；
        3. 若母本无 url-test / 自动选择组，再尝试去掉前缀 Emoji/符号按名称匹配（如 '🚀 节点选择' -> '🔰 节点选择'）；
        4. 若母本中完全找不到对应目标，则移除该字段，避免 Clash / Mihomo / OpenClash 启动报错。
        """
        def normalize_group_label(name: str) -> str:
            # 去掉 Emoji、标点符号与空白，仅保留中英文和数字用于模糊匹配
            return re.sub(r"[^\w\u4e00-\u9fff]+", "", str(name or "")).strip().lower()

        valid_targets = {"DIRECT", "REJECT"}
        for p in proxies:
            if isinstance(p, dict) and p.get("name"):
                valid_targets.add(str(p["name"]).strip())

        group_norm_map: Dict[str, str] = {}
        preferred_auto_group: Optional[str] = None
        first_url_test_group: Optional[str] = None

        for g in proxy_groups:
            if isinstance(g, dict) and g.get("name"):
                g_name = str(g["name"]).strip()
                g_type = str(g.get("type") or "").strip().lower()
                valid_targets.add(g_name)
                norm = normalize_group_label(g_name)
                if norm and norm not in group_norm_map:
                    group_norm_map[norm] = g_name
                if not preferred_auto_group and norm in ("自动选择", "自动测速", "auto", "urltest"):
                    preferred_auto_group = g_name
                if not first_url_test_group and g_type in ("url-test", "fallback"):
                    first_url_test_group = g_name

        default_relay_group = preferred_auto_group or first_url_test_group

        fixed_count = 0
        for p in proxies:
            if isinstance(p, dict) and "dialer-proxy" in p:
                dp = str(p.get("dialer-proxy") or "").strip()
                if not dp:
                    p.pop("dialer-proxy", None)
                    fixed_count += 1
                    continue
                if dp in valid_targets:
                    continue

                p_name = str(p.get("name") or "").strip()
                norm_dp = normalize_group_label(dp)
                # 优先映射到母本的自动选择/url-test 中转组（避免与 🔰 节点选择 形成自循环）
                mapped_group = default_relay_group or group_norm_map.get(norm_dp)
                if mapped_group and mapped_group != p_name:
                    p["dialer-proxy"] = mapped_group
                    fixed_count += 1
                else:
                    p.pop("dialer-proxy", None)
                    fixed_count += 1
        return fixed_count

    @classmethod
    def get_profile_structure(cls, profile_name: str) -> Dict[str, Any]:
        """获取母本完整解析结构（包含所有节点配置与策略组配置详情）"""
        path = cls.get_profile_path(profile_name)
        if not path.exists():
            raise FileNotFoundError(f"母本 {profile_name} 不存在")

        yaml = get_yaml_instance()
        with open(path, "r", encoding="utf-8") as f:
            raw_content = f.read()

        data = yaml.load(raw_content) or {}
        proxies = data.get("proxies") or []
        proxy_groups = data.get("proxy-groups") or []
        rules = data.get("rules") or []

        clean_proxies = [dict(p) for p in proxies if isinstance(p, dict)]
        clean_groups = []
        for g in proxy_groups:
            if isinstance(g, dict):
                g_dict = dict(g)
                g_dict["proxies"] = list(g_dict.get("proxies") or [])
                clean_groups.append(g_dict)

        return {
            "name": path.name,
            "proxies": clean_proxies,
            "proxy_groups": clean_groups,
            "rules": [str(r) for r in rules if r] if isinstance(rules, list) else [],
            "rules_count": len(rules) if isinstance(rules, list) else 0,
            "raw_yaml": raw_content
        }

    @classmethod
    def save_profile_structure(
        cls,
        profile_name: str,
        proxies: List[Dict[str, Any]],
        proxy_groups: List[Dict[str, Any]],
        rules: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """可视化保存母本中的节点与策略组配置，无损保留注释及其他顶级配置"""
        path = cls.get_profile_path(profile_name)
        if not path.exists():
            raise FileNotFoundError(f"母本 {profile_name} 不存在")

        yaml = get_yaml_instance()
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.load(f) or {}

        cls.sanitize_dangling_dialer_proxies(proxies, proxy_groups)

        data["proxies"] = proxies
        data["proxy-groups"] = proxy_groups
        if rules is not None:
            data["rules"] = rules

        # 确保母本开启真实延迟测试 (Unified Delay) 与 TCP 并发连接
        if "unified-delay" not in data:
            data["unified-delay"] = True
        if "tcp-concurrent" not in data:
            data["tcp-concurrent"] = True

        cls.create_backup(profile_name)

        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(data, f)

        with open(path, "r", encoding="utf-8") as f:
            updated_content = f.read()

        return {
            "success": True,
            "message": "母本配置保存成功，已生成快照备份",
            "proxy_count": len(proxies),
            "group_count": len(proxy_groups),
            "rules_count": len(data.get("rules") or []),
            "raw_yaml": updated_content
        }

    @classmethod
    def preview_profile_yaml(
        cls,
        profile_name: str,
        proxies: List[Dict[str, Any]],
        proxy_groups: List[Dict[str, Any]],
        rules: Optional[List[str]] = None
    ) -> str:
        """根据当前修改的节点和策略组生成 YAML 预览文本（不保存至磁盘）"""
        path = cls.get_profile_path(profile_name)
        yaml = get_yaml_instance()

        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.load(f) or {}
        else:
            data = {}

        cls.sanitize_dangling_dialer_proxies(proxies, proxy_groups)

        data["proxies"] = proxies
        data["proxy-groups"] = proxy_groups
        if rules is not None:
            data["rules"] = rules

        # 确保母本开启真实延迟测试 (Unified Delay) 与 TCP 并发连接
        if "unified-delay" not in data:
            data["unified-delay"] = True
        if "tcp-concurrent" not in data:
            data["tcp-concurrent"] = True

        buf = StringIO()
        yaml.dump(data, buf)
        return buf.getvalue()

    @classmethod
    def parse_yaml_to_structure(cls, content: str) -> Dict[str, Any]:
        """解析用户在源码编辑框中输入的 YAML 文本为结构化节点与策略组"""
        yaml = get_yaml_instance()
        data = yaml.load(content)
        if not isinstance(data, dict):
            raise ValueError("YAML 格式错误：根对象必须是一个字典映射")

        proxies = data.get("proxies") or []
        proxy_groups = data.get("proxy-groups") or []
        rules = data.get("rules") or []

        clean_proxies = [dict(p) for p in proxies if isinstance(p, dict)]
        clean_groups = []
        for g in proxy_groups:
            if isinstance(g, dict):
                g_dict = dict(g)
                g_dict["proxies"] = list(g_dict.get("proxies") or [])
                clean_groups.append(g_dict)

        clean_rules = [str(r) for r in rules if r] if isinstance(rules, list) else []

        return {
            "proxies": clean_proxies,
            "proxy_groups": clean_groups,
            "rules": clean_rules,
            "rules_count": len(clean_rules)
        }
