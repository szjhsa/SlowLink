"""Built-in SlowLink rule generation hooks.

The core only asks the active plugin to generate a pattern. All code and
lottery knowledge stays in this plugin package.
"""

import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import regex as _regex

from plugin_runtime import load_plugin_module


BUSINESS_MATCH_RULES = [
    {"name": "Whitelist 完整码", "rule_type": "code", "ascii": True, "requires_code": True, "pattern": r"(?:^|(?<=[\s:：，,]))[^\s*`\-:：，,]+(?:-[^\s*`\-:：，,]+)*-Whitelist_(?:(?a:[A-Za-z0-9]{10})|(?=[^\s*`]*[\u3400-\u9fff])(?=(?:[^A-Za-z0-9\s*`]*(?a:[A-Za-z0-9])){10}[^A-Za-z0-9\s*`]*(?=$|\s))[^\s*`]+?)(?=$|\s|[，。！？？；：、）】]|[,.;:)\]}>`~*](?![A-Za-z0-9_-]))"},
    {"name": "Register/Renew 连字符码", "rule_type": "code", "requires_code": True, "pattern": r"(?<![A-Za-z0-9-])[A-Za-z0-9\u3400-\u9fff]{1,24}-(?:Register|Renew)-[A-Za-z0-9\u3400-\u9fff]{1,24}(?:-[A-Za-z0-9\u3400-\u9fff]{1,24}){1,4}(?=$|\s|[，。！？？；：、）】]|[,.;:)\]}>`~*](?![A-Za-z0-9_-]))"},
    {"name": "CK 完整码", "rule_type": "code", "requires_code": True, "pattern": r"(?<![A-Za-z0-9])CK[^\s]{12}(?=$|\s|[，。！？？；：、】]|[,.;:)\]}>`~*](?![A-Za-z0-9_-]))"},
    {"name": "网页 invite 码", "rule_type": "code", "requires_code": True, "pattern": r"(?i)https?://[^\s/]+/invite/(?:[a-z0-9]{6}|[a-z0-9]{8})(?![a-z0-9])"},
    {"name": "Register/Renew 完整码", "rule_type": "code", "requires_code": True, "pattern": r"^(?!.*码使用)(?:[ \t]*\d{1,4}[.、)]\s*)?(?:[^\s-]+-)+\d+(?:-[^\s-]+)*-(?:Register|Renew)_[^\s`]+$"},
    {"name": "注册公告", "rule_type": "keyword", "guard_topic": "registration", "format_gate": "registration_structured", "pattern": r"(?m)^(?:[🫧🎫🎟️🎭🤖⏳][^\n]*(?:自由|定时)注册|[🎉✨📱⏰][^\n]*开放注册)[^\n]*$"},
    {"name": "开注状态", "rule_type": "keyword", "guard_topic": "registration", "pattern": r"(?m)^[^\n]*(?:当前)?开注状态\s*(?:[|｜:：]\s*)(?:True|ON|开启|开放|1|已开启)(?=$|\s|[，。！？？；：、）】]|[,.;:)\]}>`~*])"},
    {"name": "开放注册中", "rule_type": "keyword", "guard_topic": "registration", "pattern": r"(?m)^[ \t]*📝\s*开放注册中[ \t]*$"},
    {"name": "全局抽奖", "rule_type": "lottery", "guard_topic": "lottery", "format_gate": "lottery_structured", "pattern": r"(?m)^[^\n]*(?:抽奖活动已开始|新的抽奖已经创建|抽奖信息|🎁\s*奖品内容|奖品内容\s*[:：])[^\n]*$"},
    {"name": "刮刮乐活动", "rule_type": "lottery", "guard_topic": "lottery", "requires_lottery_context": True, "pattern": r"(?m)^[^\n]*刮刮乐[^\n]*$"},
    {"name": "抽奖活动已开始", "rule_type": "lottery", "guard_topic": "lottery", "pattern": r"(?m)^抽奖活动已开始！?$"},
    {"name": "抽奖开始啦", "rule_type": "lottery", "guard_topic": "lottery", "pattern": r"🎁 抽奖开始啦"},
    {"name": "奖品内容行", "rule_type": "lottery", "guard_topic": "lottery", "format_gate": "lottery_structured", "pattern": r"(?m)^\n?🎁\s*\**\s*奖品内容\s*(?:[:：]\s*)?"},
    {"name": "通用抽奖活动", "rule_type": "lottery", "guard_topic": "lottery", "format_gate": "lottery_structured", "pattern": r"发起了通用抽奖活动"},
    {"name": "祝参与者好运", "rule_type": "lottery", "guard_topic": "lottery", "format_gate": "lottery_structured", "pattern": r"🍀 祝所有参与者好运！"},
    {"name": "新抽奖创建", "rule_type": "lottery", "guard_topic": "lottery", "pattern": r"新的抽奖已经创建[ \t\r\n\u200b\u200c\u200d\ufeff]*抽奖信息"},
    {"name": "抽奖活动标记", "rule_type": "lottery", "guard_topic": "lottery", "pattern": r"🎉 抽奖活动已开始!"},
    {"name": "结构化抽奖事件", "rule_type": "lottery", "guard_topic": "lottery", "format_gate": "lottery_structural", "pattern": r"(?m)^[^\n]*(?:开奖时间|开奖日期|截止时间|奖品(?:内容)?|参与条件|参与要求|参与方式|参与关键词|抽奖条件|口令)[^\n]*$"},
    {"name": "生成码提示", "rule_type": "code", "requires_code": True, "reject_in_instruction": True, "pattern": r"已为您生成了"},
    {"name": "新兑换码提示", "rule_type": "code", "requires_code": True, "reject_in_instruction": True, "pattern": r"新的兑换码已生成"},
    {"name": "生成提示", "rule_type": "code", "requires_code": True, "reject_in_instruction": True, "pattern": r"🎁 已生成"},
    {"name": "小虎揍生成提示", "rule_type": "code", "requires_code": True, "reject_in_instruction": True, "pattern": r"为小虎揍们生成了"},
    {"name": "虎揍快来", "rule_type": "keyword", "reject_in_instruction": True, "pattern": r"(?m)^[ \t]*虎揍快来[ \t]*$"},
]

_BUSINESS_MATCH_CACHE = {"signature": None, "compiled": []}
_FORMAT_GATE_CACHE = {"signature": None, "profiles": {}}

LOTTERY_EVENT_CONTEXT_RE = _regex.compile(
    r"(?m)^[ \t]*(?:"
    r"(?:🎁\s*)?(?:奖品内容|奖品)\s*(?=[:：|｜]|$)"
    r"|(?:🎰\s*)?(?:开奖模式|开奖方式|开奖时间|开奖日期)\s*[:：|｜]"
    r"|(?:⏰\s*)?(?:截止时间|开始时间)\s*[:：|｜]"
    r"|(?:🔑\s*)?参与(?:关键词|要求)\s*[:：|｜]"
    r"|(?:🆔\s*)?(?:抽奖\s*ID|lottery\s*id)\s*[:：|｜]"
    r"|随机种子(?:哈希)?\s*[:：|｜]"
    r"|抽奖条件\s*[:：|｜]"
    r"|(?:📣\s*)?发布群组\s*[:：|｜]"
    r")",
    _regex.I,
)

BUSINESS_INSTRUCTION_RE = _regex.compile(
    r"(?:本群玩法|玩法说明|使用说明|操作说明|功能介绍|功能说明|规则说明|具体规则|"
    r"群规|教程|示例|这几个字|这句话|字样|当机器人|"
    r"机器人会[^\n]{0,20}(?:发送|回复|推送|显示)|界面说明|如果看到|"
    r"看到[^\n]{0,40}(?:就|代表|表示|意味着)|"
    r"表示(?:已)?(?:开放|关闭|开启|结束|开始|成功)|意思是|意味着)"
)

LOTTERY_RESULT_RE = _regex.compile(
    r"(?m)^[^\n]*(?:"
    r"到时间啦[^\n]{0,40}开奖|开奖啦\s*$|"
    r"开奖结果(?:如下)?\s*[:：]?\s*$|已开奖\s*[:：]?\s*$|"
    r"开奖公告\s*[:：]?\s*$|开奖公示|开奖记录|开奖详情|"
    r"中奖信息\s*[:：]?\s*$|中奖公示|中奖结果|"
    r"中奖名单(?:如下)?\s*[:：]?\s*$|中奖群友\s*[:：]?\s*$|"
    r"幸运名单公布|获奖名单\s*[:：]?\s*$|恭喜以下中奖|恭喜中奖"
    r")[^\n]*$"
)
DEFAULT_LOTTERY_TIME_LABELS = (
    "截止时间",
    "截止日期",
    "开奖时间",
    "开奖日期",
    "定时开奖",
    "活动截止",
)
LOTTERY_DATETIME_RE = re.compile(
    r"(?P<year>\d{4})[-/年](?P<month>\d{1,2})[-/月](?P<day>\d{1,2})"
    r"(?:日)?\s+"
    r"(?P<hour>\d{1,2})(?:时|:)(?P<minute>\d{1,2})"
    r"(?:(?:分|:)(?P<second>\d{1,2}))?(?:秒)?",
    re.I,
)

# CK 候选串可能被句尾标点污染（例如 "ck.wenjian.de。"），所以先取完整的
# 非空白串，去掉尾部标点后再判定；否则域名带上标点就能绕过域名弱码检测。
CK_CANDIDATE_RE = _regex.compile(
    r"(?<![A-Za-z0-9])CK([^\s]{4,})",
    _regex.I,
)
CK_TRAILING_PUNCT_RE = _regex.compile(r"[\s，。！？？；：、）】…·,.;:!?)\]}<>`~*]+$")
# 与 CK 规则一致：CK 之后固定 12 位。弱码判定只看这 12 位，
# 否则压缩掉空白后，正文里的数字字母（如 “115ck”）会被并进候选串，误判成强码。
CK_CODE_WINDOW = 12
CK_DOMAIN_RE = _regex.compile(
    r"(?i)^\.?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}$"
)
CK_URL_PATH_RE = _regex.compile(r"[/?#]")
CK_INVALID_SUFFIX_RE = _regex.compile(
    r"(?:已封禁|封禁|已使用|已过期|失效|已兑换|已领取|已注册)"
)

REGISTRATION_EVENT_CONTEXT_RE = _regex.compile(
    r"(?m)^[ \t]*(?:"
    r"(?:[🎫🎟️🎭🤖]\s*)?(?:总注册限制|注册限制|已注册人数|注册人数|"
    r"剩余可注册(?:人数)?|剩余名额|bot使用人数)\s*[|｜:：]"
    r"|(?:已开启|开启)\s*(?:自由|定时)注册"
    r"|开放注册已开启"
    r"|(?:私聊机器人\s*)?发送\s*/register\b"
    r")",
    _regex.I,
)

LEGACY_BUSINESS_MATCH_PATTERNS = [
    r"(?:^|(?<=[\s:：，,]))[^\s*`\-:：，,]+(?:-[^\s*`\-:：，,]+)*-Whitelist_(?:(?a:[A-Za-z0-9]{10})|(?=[^\s*`]*[\u3400-\u9fff])(?=(?:[^A-Za-z0-9\s*`]*[A-Za-z0-9]){10}[^A-Za-z0-9\s*`]*(?=$|\s))[^\s*`]+?)(?=$|\s|[，。！？？；：、）】]|[,.;:)\]}>`~*](?![A-Za-z0-9_-]))",
]


LOTTERY_ID_LINE_RE = re.compile(
    r"(?m)^[^\n]*(?:抽奖\s*ID|lottery\s*id)\s*[:：]\s*\S+",
    re.I,
)
LOTTERY_SEED_LINE_RE = re.compile(
    r"(?m)^[^\n]*(?:随机种子(?:哈希)?|random\s+seed(?:\s+hash)?)\s*[:：]\s*\S+",
    re.I,
)
LOTTERY_MARKERS = ("抽奖活动已开始", "刮刮乐", "奖品内容", "抽奖信息", "新的抽奖已经创建")
REGISTER_RENEW_CODE_RE = _regex.compile(
    r"(?<![A-Za-z0-9_-])([^\s/?&=#]+(?:-[^\s/?&=#]+)*-\d+-(?:Register|Renew)_[^\s*`]+)",
    re.I,
)
WHITELIST_CODE_RE = _regex.compile(
    r"([^\s*`]+-Whitelist_[^\s*`]+)",
    re.I,
)
INVITE_CODE_RE = _regex.compile(r"\b(INV-[A-Z0-9]+(?:-[A-Z0-9]+)+)\b", re.I)
BARE_CODE_RE = _regex.compile(
    r"(?<![A-Za-z0-9])([A-Za-z]{2,8}[A-Za-z0-9]{4,56})(?![A-Za-z0-9])"
)


def _code_impl():
    module = load_plugin_module("code_rules_impl")
    if module is None:
        raise RuntimeError("插件缺少 code_rules_impl")
    return module


def extract_code_detail(payload):
    if not isinstance(payload, dict):
        return {}
    return _code_impl().extract_code_detail(
        str(payload.get("text") or ""),
        trigger_only=bool(payload.get("trigger_only")),
        safe_only=bool(payload.get("safe_only", True)),
        rules=payload.get("rules"),
    )


def extract_code_identities(payload):
    if not isinstance(payload, dict):
        return []
    return _code_impl().extract_code_identities(
        str(payload.get("text") or ""),
        rules=payload.get("rules"),
    )


def extract_dedup_identities(payload):
    if not isinstance(payload, dict):
        return []
    return _code_impl().extract_code_identities(str(payload.get("text") or ""))


def normalize_dedup_identity(payload):
    if not isinstance(payload, dict):
        return ""
    return _code_impl().normalize_code_identity(
        str(payload.get("identity") or "")
    )


def normalize_code_identity(payload):
    if not isinstance(payload, dict):
        return ""
    return _code_impl().normalize_code_identity(
        str(payload.get("identity") or "")
    )


def normalize_code_rule(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("rule"), dict):
        return None
    return _code_impl()._normalize_rule(payload.get("rule") or {})


def extract_markdown_code(payload):
    if not isinstance(payload, dict):
        return ""
    return _code_impl()._extract_markdown_register_renew_code(
        str(payload.get("text") or "")
    )


def _dedup_impl():
    module = load_plugin_module("dedup_impl")
    if module is None:
        raise RuntimeError("插件缺少 dedup_impl")
    return module


def _storage_impl():
    module = load_plugin_module("storage_impl")
    if module is None:
        raise RuntimeError("插件缺少 storage_impl")
    return module


def get_storage_config(payload):
    return _storage_impl().storage_config()


def build_dedup_profile(payload):
    if not isinstance(payload, dict):
        return None
    identities = payload.get("identities")
    if not isinstance(identities, list):
        identities = payload.get("code_identities") or []
    profile = _dedup_impl().build_profile(
        str(payload.get("text") or ""),
        str(payload.get("message_link") or ""),
        str(payload.get("source") or ""),
        policy=payload.get("policy") if isinstance(payload.get("policy"), dict) else None,
        code_identities=identities,
    )
    if not isinstance(profile, dict):
        return profile
    activity = str(profile.get("activity") or "other")
    ttl_keys = {
        "register": "dedup_register_minutes",
        "invite": "dedup_invite_minutes",
        "code": "dedup_code_minutes",
        "lottery": "dedup_lottery_minutes",
        "joint_lottery": "dedup_joint_lottery_minutes",
        "long_term": "dedup_long_term_minutes",
        "other": "dedup_other_minutes",
    }
    profile.setdefault("ttl_key", ttl_keys.get(activity, "dedup_other_minutes"))
    profile.setdefault(
        "correlation_keys",
        [
            value
            for value in (
                profile.get("lottery_template_identity") or "",
                profile.get("lottery_global_identity") or "",
            )
            if value
        ],
    )
    profile.setdefault("strict_identity_conflict", bool(profile.get("lottery_identity")))
    profile.setdefault(
        "identity_conflict_prefix",
        "lottery:" if profile.get("lottery_identity") else "",
    )
    correlation_mode = str(payload.get("correlation_mode") or "")
    if correlation_mode not in {"global", "id", "off"}:
        correlation_mode = "global" if profile.get("correlation_keys") else "off"
    profile["correlation_mode"] = correlation_mode
    profile.setdefault("correlation_key_prefix", "dedup:lottery-template:")
    profile.setdefault("collision_list", "dedup:collisions")
    profile.setdefault(
        "reason_category",
        (
            "identity_fallback"
            if profile.get("identity_fallback")
            else "code"
            if profile.get("dedup_strategy") == "code_identity"
            else "lottery_id"
            if profile.get("lottery_identity")
            else "text"
        ),
    )
    profile.setdefault(
        "reason_labels",
        {
            "no_ttl": "该类型已设置为不去重",
            "identity_fallback": "未识别到完整码，按相同文本内容重复（{ttl}分钟内）",
            "code": "相同完整码重复（{ttl}分钟内）",
            "lottery_id": "相同抽奖 ID 重复（{ttl}分钟内）",
            "text": "相同文本内容重复（{ttl}分钟内）",
            "link": "同一条原消息链接重复（{ttl}分钟内）",
            "template": "同一抽奖的不同模板重复（10分钟内）",
        },
    )
    return profile


def normalize_dedup_text(payload):
    if not isinstance(payload, dict):
        return None
    return _dedup_impl().normalize_for_text_dedup(str(payload.get("text") or ""))


def classify_activity(payload):
    if not isinstance(payload, dict):
        return None
    return _dedup_impl().classify_activity(str(payload.get("text") or ""))


def dedup_ttl_policy(payload):
    if not isinstance(payload, dict):
        return None
    return _dedup_impl().ttl_policy_for_text(str(payload.get("text") or ""))


def register_renew_fingerprints(payload):
    if not isinstance(payload, dict):
        return []
    return _dedup_impl()._register_renew_code_fingerprints(
        str(payload.get("text") or "")
    )


def invite_path_fingerprints(payload):
    if not isinstance(payload, dict):
        return []
    return _dedup_impl()._invite_path_code_fingerprints(
        str(payload.get("text") or "")
    )


def extract_lottery_identity(payload):
    if not isinstance(payload, dict):
        return None
    return _dedup_impl().extract_lottery_identity(str(payload.get("text") or ""))


def extract_lottery_global_identity(payload):
    if not isinstance(payload, dict):
        return None
    return _dedup_impl().extract_lottery_global_identity(
        str(payload.get("text") or "")
    )


def extract_lottery_template_identity(payload):
    if not isinstance(payload, dict):
        return None
    return _dedup_impl().extract_lottery_template_identity(
        str(payload.get("text") or ""),
        str(payload.get("message_link") or ""),
        str(payload.get("source") or ""),
    )


def ttl_minutes_for_profile(payload):
    if not isinstance(payload, dict):
        return None
    profile = payload.get("profile")
    if not isinstance(profile, dict):
        return None
    fallback = payload.get("fallback")
    if fallback is not None:
        fallback = int(fallback)
    return _dedup_impl().ttl_minutes_for_profile(profile, fallback)


def _compile_pattern(value, flags=0):
    pattern = str(value or "").strip()
    if not pattern:
        return re.compile(r"(?!)", flags)
    try:
        return re.compile(pattern, flags)
    except re.error:
        return re.compile(r"(?!)", flags)


def _has_any(text: str, words) -> bool:
    low = str(text or "").lower()
    return any(str(word or "").lower() in low for word in words if str(word or ""))


def _parse_lottery_datetime(value: str, tz: ZoneInfo):
    text = re.sub(r"[`*_~]+", " ", str(value or ""))
    match = LOTTERY_DATETIME_RE.search(text)
    if not match:
        return None
    try:
        return datetime(
            int(match.group("year")),
            int(match.group("month")),
            int(match.group("day")),
            int(match.group("hour")),
            int(match.group("minute")),
            int(match.group("second") or 0),
            tzinfo=tz,
        )
    except (TypeError, ValueError):
        return None


def _lottery_expired(payload: dict, now: datetime | None = None) -> bool:
    config = payload.get("config") if isinstance(payload.get("config"), dict) else {}
    timezone_name = str(config.get("lottery_timezone") or "Asia/Shanghai")
    try:
        tz = ZoneInfo(timezone_name)
    except Exception:
        tz = ZoneInfo("Asia/Shanghai")
    text = str(payload.get("text") or "")
    lines = text.splitlines()
    raw_labels = config.get("lottery_time_labels")
    labels = (
        [str(value) for value in raw_labels if str(value).strip()]
        if isinstance(raw_labels, list)
        else list(DEFAULT_LOTTERY_TIME_LABELS)
    )
    labels = labels or list(DEFAULT_LOTTERY_TIME_LABELS)
    label_re = re.compile(
        r"^(?P<label>"
        + "|".join(
            re.escape(label)
            for label in sorted(labels, key=len, reverse=True)
        )
        + r")\s*[:：]?\s*(?P<value>.*)$",
        re.I,
    )
    event_times = []
    for index, line in enumerate(lines):
        candidate = re.sub(r"^[^\w\u3400-\u9fff]+", "", line.strip())
        match = label_re.match(candidate)
        if not match:
            continue
        value = str(match.group("value") or "").strip()
        parsed = _parse_lottery_datetime(value, tz)
        if parsed is None:
            for following in lines[index + 1:]:
                if following.strip():
                    parsed = _parse_lottery_datetime(following, tz)
                    break
        if parsed is not None:
            event_times.append(parsed)
    if not event_times:
        return False
    current = now or datetime.now(tz)
    if current.tzinfo is None:
        current = current.replace(tzinfo=tz)
    try:
        grace_minutes = max(
            0,
            int(config.get("lottery_expired_grace_minutes", 5)),
        )
    except (TypeError, ValueError):
        grace_minutes = 5
    return max(event_times) + timedelta(minutes=grace_minutes) < current


def _looks_like_lottery_text(payload: dict) -> bool:
    rule_policy = payload.get("rule_policy")
    if isinstance(rule_policy, dict) and str(rule_policy.get("rule_type") or "") == "lottery":
        return True
    text = str(payload.get("text") or "")
    return any(
        marker in text
        for marker in (
            *LOTTERY_MARKERS,
            "抽奖",
            "开奖",
            "中奖",
            "奖品",
        )
    )


def _usage_notice(payload: dict, normalized: str, compact: str) -> bool:
    config = payload.get("config") if isinstance(payload.get("config"), dict) else {}
    code_line_re = _compile_pattern(config.get("code_line_pattern"), re.I)
    inv_code_re = _compile_pattern(config.get("inv_code_pattern"), re.I)
    usage_status_re = _compile_pattern(config.get("usage_status_pattern"), re.I)
    register_patterns = load_plugin_module("register_code_patterns")
    hyphen_pattern = (
        getattr(register_patterns, "HYPHEN_REGISTER_RENEW_PATTERN", r"(?!)")
        if register_patterns is not None
        else r"(?!)"
    )
    hyphen_re = re.compile(hyphen_pattern, re.I | re.M)
    hard_words = list(config.get("usage_hard_words") or [])

    low = normalized.lower()
    compact_low = compact.lower()
    has_status_field = bool(usage_status_re.search(normalized) or usage_status_re.search(compact))
    has_invite_info = (
        "可使用次数" in normalized
        or "邀请有效期" in normalized
        or "注册链接" in normalized
        or "注册权益" in normalized
        or "register?code=" in low
        or "register_" in compact_low
        or "renew_" in compact_low
        or bool(hyphen_re.search(compact))
        or bool(code_line_re.search(compact))
        or bool(inv_code_re.search(compact))
    )
    if has_status_field and has_invite_info:
        return False

    if not _has_any(normalized, hard_words) and not _has_any(compact, hard_words):
        return False

    try:
        from code_rules import extract_code_detail

        code_detail = extract_code_detail(normalized) or extract_code_detail(compact)
    except Exception:
        code_detail = {}
    if code_detail or code_line_re.search(compact) or "register_" in compact_low or "renew_" in compact_low:
        return True
    return any(
        marker in normalized
        for marker in ("邀请码", "注册码", "注册代码", "兑换码", "激活码")
    )


def _closed_register_notice(payload: dict, normalized: str, compact: str) -> bool:
    config = payload.get("config") if isinstance(payload.get("config"), dict) else {}
    status_re = _compile_pattern(
        config.get("registration_status_pattern"),
        re.I,
    )
    closed_re = _compile_pattern(config.get("closed_register_pattern"), re.I)
    exhausted_re = _compile_pattern(config.get("exhausted_register_pattern"), re.I)
    closed_states = {
        str(value).strip().lower()
        for value in (config.get("closed_registration_states") or [])
    }
    status_match = status_re.search(normalized)
    if status_match:
        value = str(status_match.group("state") or "").strip().lower()
        if value in closed_states:
            return True

    if not any(
        marker in normalized or marker in compact
        for marker in ("自由注册", "开放注册", "注册开放", "开注", "注册")
    ):
        return False
    if exhausted_re.search(normalized) or exhausted_re.search(compact):
        return True
    return bool(closed_re.search(normalized) or closed_re.search(compact))


def _registration_success_notice(payload: dict, normalized: str, compact: str) -> bool:
    config = payload.get("config") if isinstance(payload.get("config"), dict) else {}
    success_re = _compile_pattern(
        config.get("registration_success_pattern"),
        re.I,
    )
    markers = list(config.get("registration_account_markers") or [])
    if not (success_re.search(normalized) or success_re.search(compact)):
        return False
    return any(marker in normalized or marker in compact for marker in markers)


def _format_gate_profiles(config=None) -> dict:
    config = config if isinstance(config, dict) else {}
    if not isinstance(config, dict):
        return {}
    signature = repr(config)
    if signature == _FORMAT_GATE_CACHE["signature"]:
        return _FORMAT_GATE_CACHE["profiles"]
    profiles = {}
    for name, raw_profile in config.items():
        if not isinstance(raw_profile, dict):
            continue
        def values(field):
            raw_values = raw_profile.get(field)
            if not isinstance(raw_values, list):
                return []
            return [str(value) for value in raw_values if str(value)]
        try:
            min_hits = max(0, int(raw_profile.get("regex_min_hits") or 0))
        except (TypeError, ValueError):
            min_hits = 0
        profile = {
            "applies_to_rule_types": [
                value.strip().lower()
                for value in values("applies_to_rule_types")
                if value.strip()
            ],
            "all": values("all"),
            "any": values("any"),
            "exclude": values("exclude"),
            "regex_any": [
                _compile_pattern(value, re.I | re.M)
                for value in values("regex_any")
                if value.strip()
            ],
            "regex_min_hits": min_hits,
            "regex_min_hits_patterns": [
                _compile_pattern(value, re.I | re.M)
                for value in values("regex_min_hits_patterns")
                if value.strip()
            ],
        }
        profiles[str(name)] = profile
    _FORMAT_GATE_CACHE.update({"signature": signature, "profiles": profiles})
    return profiles


def _business_format_gate(
    gate_name: str,
    candidates,
    format_gates=None,
    rule_type: str = "",
) -> tuple[bool, str]:
    name = str(gate_name or "").strip()
    if not name:
        return True, ""
    profile = _format_gate_profiles(format_gates).get(name)
    if not profile:
        return True, ""
    applies_to = profile["applies_to_rule_types"]
    if applies_to and str(rule_type or "").strip().lower() not in applies_to:
        return True, ""
    texts = [str(value or "") for value in candidates]
    folded = [value.casefold() for value in texts]

    def has_term(term: str) -> bool:
        needle = term.casefold()
        return bool(needle and any(needle in value for value in folded))

    if any(has_term(term) for term in profile["exclude"]):
        return False, f"format_excluded:{name}"
    if profile["all"] and not all(has_term(term) for term in profile["all"]):
        return False, f"format_missing_all:{name}"
    if profile["any"] and not any(has_term(term) for term in profile["any"]):
        return False, f"format_missing_any:{name}"
    if profile["regex_any"] and not any(
        pattern.search(value)
        for pattern in profile["regex_any"]
        for value in texts
    ):
        return False, f"format_missing_regex:{name}"
    hit_patterns = profile["regex_min_hits_patterns"]
    if profile["regex_min_hits"] > 0:
        hits = sum(
            1
            for pattern in hit_patterns
            if any(pattern.search(value) for value in texts)
        )
        if hits < profile["regex_min_hits"]:
            return False, f"format_min_hits:{name}"
    return True, ""


def analyze_match_guards(payload):
    if not isinstance(payload, dict):
        return None
    normalized = str(payload.get("text") or "")
    compact = str(payload.get("compact") or re.sub(r"\s+", "", normalized))
    return {
        "usage_notice": _usage_notice(payload, normalized, compact),
        "closed_register_notice": _closed_register_notice(payload, normalized, compact),
        "registration_success_notice": _registration_success_notice(
            payload,
            normalized,
            compact,
        ),
    }


def explicit_registration_status(payload):
    if not isinstance(payload, dict):
        return ""
    config = payload.get("config") if isinstance(payload.get("config"), dict) else {}
    status_re = _compile_pattern(config.get("registration_status_pattern"), re.I)
    match = status_re.search(str(payload.get("text") or ""))
    if not match:
        return ""
    value = str(match.group("state") or "").strip().lower()
    if value in {
        str(item).strip().lower()
        for item in (config.get("open_registration_states") or [])
    }:
        return "open"
    if value in {
        str(item).strip().lower()
        for item in (config.get("closed_registration_states") or [])
    }:
        return "closed"
    return ""


def _compiled_business_match_rules():
    signature = tuple(
        (
            str(rule.get("name") or ""),
            str(rule.get("pattern") or ""),
            str(rule.get("rule_type") or ""),
            bool(rule.get("requires_lottery_context")),
            str(rule.get("guard_topic") or ""),
            bool(rule.get("reject_in_instruction")),
            str(rule.get("format_gate") or ""),
        )
        for rule in BUSINESS_MATCH_RULES
    )
    if signature != _BUSINESS_MATCH_CACHE["signature"]:
        compiled = []
        for rule in BUSINESS_MATCH_RULES:
            pattern = str(rule.get("pattern") or "").strip()
            if not pattern:
                continue
            try:
                flags = _regex.I | _regex.M
                if rule.get("ascii"):
                    flags |= _regex.A
                compiled.append((rule, _regex.compile(pattern, flags)))
            except _regex.error:
                continue
        _BUSINESS_MATCH_CACHE.update({"signature": signature, "compiled": compiled})
    return _BUSINESS_MATCH_CACHE["compiled"]


def match_plugin_event(payload):
    if not isinstance(payload, dict):
        return None
    original = str(payload.get("text") or "")
    normalized = str(payload.get("normalized") or original)
    compact = str(payload.get("compact") or re.sub(r"\s+", "", normalized))
    rule_policy = payload.get("rule_policy")
    rule_type = (
        str(rule_policy.get("rule_type") or "").strip().lower()
        if isinstance(rule_policy, dict)
        else ""
    )
    if _looks_like_lottery_text(payload) and any(
        LOTTERY_RESULT_RE.search(candidate)
        for candidate in (original, normalized, compact)
    ):
        return {
            "matched": False,
            "suppressed": True,
            "reason": "lottery_result",
        }

    def _code_detail():
        try:
            return (
                _code_impl().extract_code_detail(normalized)
                or _code_impl().extract_code_detail(compact)
                or {}
            )
        except Exception:
            return {}

    detail = _code_detail()
    ck_candidates = []
    for candidate in (original, normalized, compact):
        for match in CK_CANDIDATE_RE.finditer(candidate):
            prefix = candidate[max(0, match.start() - 8):match.start()]
            suffix = CK_TRAILING_PUNCT_RE.sub(
                "", match.group(1)[:CK_CODE_WINDOW]
            )
            ck_candidates.append((
                suffix,
                "://" in prefix,
            ))
    if ck_candidates and all(
        (
            sum(ch.isascii() and ch.isalnum() for ch in suffix) < 4
            or not suffix.isascii()
            or bool(CK_DOMAIN_RE.fullmatch(suffix))
            or bool(CK_URL_PATH_RE.search(suffix))
            or bool(CK_INVALID_SUFFIX_RE.search(suffix))
            or in_url
        )
        for suffix, in_url in ck_candidates
    ):
        return {
            "matched": False,
            "suppressed": True,
            "reason": "weak_ck_code",
        }

    is_instruction_text = any(
        BUSINESS_INSTRUCTION_RE.search(candidate)
        for candidate in (original, normalized, compact)
    )
    if is_instruction_text and not (
        str(detail.get("code") or "")
        or any(
            LOTTERY_EVENT_CONTEXT_RE.search(candidate)
            for candidate in (original, normalized, compact)
        )
        or any(
            REGISTRATION_EVENT_CONTEXT_RE.search(candidate)
            for candidate in (original, normalized, compact)
        )
    ):
        return {
            "matched": False,
            "suppressed": True,
            "reason": "instruction_text",
        }

    suppressed = False
    suppressed_reason = "instruction_text"
    for rule, compiled in _compiled_business_match_rules():
        for candidate in (original, normalized, compact):
            try:
                match = compiled.search(candidate, timeout=0.05)
            except TimeoutError:
                continue
            except Exception:
                continue
            if match:
                if rule.get("requires_code") and not str(detail.get("code") or ""):
                    continue
                is_instruction = bool(BUSINESS_INSTRUCTION_RE.search(candidate))
                if rule.get("reject_in_instruction") and is_instruction:
                    suppressed = True
                    continue
                if (
                    rule.get("requires_lottery_context")
                    and not LOTTERY_EVENT_CONTEXT_RE.search(candidate)
                ):
                    suppressed = True
                    continue
                if is_instruction:
                    topic = str(rule.get("guard_topic") or "")
                    if topic == "lottery" and not LOTTERY_EVENT_CONTEXT_RE.search(candidate):
                        suppressed = True
                        continue
                    if topic == "registration" and not REGISTRATION_EVENT_CONTEXT_RE.search(candidate):
                        suppressed = True
                        continue
                format_ok, format_reason = _business_format_gate(
                    str(rule.get("format_gate") or ""),
                    (original, normalized, compact),
                    payload.get("format_gates"),
                    rule_type or str(rule.get("rule_type") or ""),
                )
                if not format_ok:
                    suppressed = True
                    if suppressed_reason != "lottery_expired":
                        suppressed_reason = format_reason
                    continue
                if (
                    str(rule.get("rule_type") or "").strip().lower()
                    == "lottery"
                    and _lottery_expired(payload)
                ):
                    suppressed = True
                    suppressed_reason = "lottery_expired"
                    continue
                return {
                    "matched": True,
                    "rule": "plugin:" + str(rule.get("name") or "event"),
                    "rule_type": str(rule.get("rule_type") or "keyword").strip().lower(),
                    "candidate": match.group(0)[:200],
                    "pattern": str(rule.get("pattern") or ""),
                    "code_detail": detail,
                }

    if suppressed:
        return {
            "matched": False,
            "suppressed": True,
            "reason": suppressed_reason,
        }

    identity = str(detail.get("identity") or "") if isinstance(detail, dict) else ""
    if (
        isinstance(detail, dict)
        and detail.get("code")
        and detail.get("safe", True)
        and identity.startswith("strong_register_renew:")
    ):
        return {
            "matched": True,
            "rule": "plugin:" + str(detail.get("name") or "码识别"),
            "rule_type": "code",
            "candidate": str(detail.get("code") or "")[:200],
            "pattern": str(detail.get("pattern") or ""),
            "code_detail": detail,
        }
    return None


def get_business_match_patterns(payload=None):
    return [
        str(rule.get("pattern") or "")
        for rule in BUSINESS_MATCH_RULES
        if str(rule.get("pattern") or "")
    ] + list(LEGACY_BUSINESS_MATCH_PATTERNS)


def _line_pattern(line: str) -> str:
    parts = [part for part in re.split(r"\s+", line.strip()) if part]
    if not parts:
        raise ValueError("没有可生成的文本")
    return r"(?m)^\s*" + r"\s+".join(re.escape(part) for part in parts) + r"\s*$"


def _looks_like_code_rule(rule: str) -> bool:
    low = str(rule or "").lower()
    if any(word in low for word in ("register", "renew", "whitelist", "invite")):
        return True
    return "[a-z" in low and ("[a-z0-9]" in low or "[a-za-z0-9]" in low)


def _select_existing_rule_pattern(sample: str, candidates) -> str:
    matches = []
    for rule in candidates:
        rule = str(rule or "").strip()
        if not rule or not _looks_like_code_rule(rule):
            continue
        try:
            if _regex.search(rule, sample, timeout=0.05):
                matches.append(rule)
        except (TimeoutError, _regex.error):
            continue
    return min(matches, key=len) if matches else ""


def _matching_existing_regex_pattern(sample: str) -> str:
    try:
        from redis_store import smembers

        rules = set(smembers("regex_rules"))
        disabled = set(smembers("regex_rules_disabled"))
        expanded = []
        for blob in rules:
            for rule in str(blob or "").split(";;"):
                rule = rule.strip()
                if rule and rule not in disabled:
                    expanded.append(rule)
        return _select_existing_rule_pattern(sample, expanded)
    except Exception:
        return ""


def _flexible_pattern_from_existing_rule(rule: str) -> str:
    match = _regex.fullmatch(
        r"^(?:\\b)?([A-Za-z]{2,16})\[[^\]]+\]\{(\d+)\}(?:\\b)?$",
        str(rule or "").strip(),
    )
    if not match:
        return ""
    prefix, length = match.groups()
    return (
        r"(?<![A-Za-z0-9])"
        + re.escape(prefix)
        + r"[^\s]{"
        + str(int(length))
        + r"}"
        + r"(?![A-Za-z0-9])"
    )


def _code_pattern(sample: str) -> tuple[str, str]:
    try:
        from code_rules import extract_code_detail

        detail = extract_code_detail(sample) or {}
        configured_pattern = str(detail.get("pattern") or "").strip()
        if configured_pattern and configured_pattern not in {
            "telegram_bot_start_register_renew",
            "web_invite_path_code",
        }:
            return configured_pattern, "使用现有码识别规则生成通用匹配"
    except Exception:
        pass

    existing_rule_pattern = _matching_existing_regex_pattern(sample)
    if existing_rule_pattern:
        flexible_pattern = _flexible_pattern_from_existing_rule(existing_rule_pattern)
        if flexible_pattern:
            return flexible_pattern, "使用已有规则的固定前缀，后续位置允许中文、星号和符号"
        return existing_rule_pattern, "使用已有规则中的码格式生成通用匹配"

    try:
        match = REGISTER_RENEW_CODE_RE.search(sample, timeout=0.05)
    except TimeoutError:
        raise ValueError("码子识别超时，请缩短样例后重试")
    code = match.group(1).strip() if match else ""
    if not code:
        match = WHITELIST_CODE_RE.search(sample)
        code = match.group(1).strip() if match else ""
    if not code:
        match = INVITE_CODE_RE.search(sample)
        code = match.group(1).strip() if match else ""
    if not code:
        for candidate in BARE_CODE_RE.findall(sample):
            if len(candidate) < 8 or not any(ch.isdigit() for ch in candidate):
                continue
            prefix = candidate[:2]
            tail_length = len(candidate) - len(prefix)
            if tail_length < 4:
                continue
            return (
                r"(?<![A-Za-z0-9])"
                + re.escape(prefix)
                + r"[^\s]"
                + "{"
                + str(tail_length)
                + r"}"
                + r"(?![A-Za-z0-9])",
                "根据固定前缀和后续随机段生成通用码规则，后续允许中文和符号",
            )
        raise ValueError("没有识别到完整码，请检查这条消息")

    for marker in ("Register_", "Renew_"):
        if marker in code:
            base = code.split(marker, 1)[0] + marker
            return (
                re.escape(base) + r"[^\s*`]{6,64}",
                "保留 Register/Renew 固定前缀，只把随机码部分改为可变匹配",
            )

    if "Whitelist_" in code:
        base = code.split("Whitelist_", 1)[0] + "Whitelist_"
        return (
            re.escape(base) + r"[^\s*`]{6,64}",
            "保留 Whitelist 固定前缀，只把随机码部分改为可变匹配",
        )

    return re.escape(code), "未识别到稳定随机段，先生成精确码规则"


def _lottery_pattern(sample: str) -> tuple[str, str]:
    if LOTTERY_ID_LINE_RE.search(sample):
        return (
            r"(?m)^[^\n]*(?:抽奖\s*ID|lottery\s*id)\s*[:：]\s*[A-Za-z0-9_-]{6,128}",
            "使用抽奖 ID 作为稳定触发点",
        )
    if LOTTERY_SEED_LINE_RE.search(sample):
        return (
            r"(?m)^[^\n]*(?:随机种子(?:哈希)?|random\s+seed(?:\s+hash)?)\s*[:：]\s*[A-Fa-f0-9]{16,128}",
            "使用随机种子作为稳定触发点",
        )

    for line in str(sample or "").splitlines():
        stripped = line.strip()
        if stripped and any(marker in stripped for marker in LOTTERY_MARKERS):
            return _line_pattern(stripped), "使用抽奖消息中的稳定标记行"
    raise ValueError("没有识别到抽奖 ID、种子或稳定标记行")


def generate_rule(payload):
    if not isinstance(payload, dict):
        return None
    strategy = str(payload.get("strategy") or "").strip().lower()
    sample = str(payload.get("sample") or "")
    if strategy == "code":
        pattern, reason = _code_pattern(sample)
        return {"pattern": pattern, "reason": reason}
    if strategy == "lottery":
        pattern, reason = _lottery_pattern(sample)
        return {"pattern": pattern, "reason": reason}
    return None
