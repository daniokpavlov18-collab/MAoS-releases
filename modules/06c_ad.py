# -*- coding: utf-8 -*-
# MAoS · модуль «ad» — Active Directory: поиск пользователя, сведения, смена пароля.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.
#
# Работает через PowerShell и встроенный в Windows System.DirectoryServices ([adsisearcher]):
# RSAT и модуль ActiveDirectory не нужны. Права — твоей доменной учётки, под которой запущен
# MAoS. Пароль передаётся в PowerShell через stdin (в командной строке процесса его не видно)
# и нигде не сохраняется.

AD_JOURNAL_FILE = os.path.join(BASE_DIR, "ad_journal.jsonl")
AD_SHARE_JOURNAL_DIR = os.path.join(ADMIN_LOGS_DIR, "AD")

AD_PROPS = ["sAMAccountName", "userPrincipalName", "displayName", "givenName", "sn", "title", "department",
            "company", "mail", "telephoneNumber", "mobile", "ipPhone", "physicalDeliveryOfficeName",
            "description", "distinguishedName", "userAccountControl", "lockoutTime", "pwdLastSet",
            "accountExpires", "lastLogonTimestamp", "badPwdCount", "badPasswordTime", "memberOf", "manager",
            "whenCreated", "whenChanged", "employeeID"]

_AD_PS_HEAD = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$in = [Console]::In.ReadToEnd() | ConvertFrom-Json
function Val($v) {
  if ($v -is [datetime]) { return $v.ToUniversalTime().ToString('o') }
  if ($v -is [byte[]]) { return '' }
  return [string]$v
}
function Pack($r, $props) {
  $o = @{}
  foreach ($n in $props) {
    $v = $r.Properties[$n.ToLower()]
    if ($v -eq $null -or $v.Count -eq 0) { continue }
    if ($n -eq 'memberOf') { $o[$n] = @($v | ForEach-Object { Val $_ }) }
    else { $o[$n] = Val $v[0] }
  }
  return $o
}
function Esc($dn) { return $dn.Replace('/', '\/') }
# под админской учёткой (если задана) или под своей; канал подписан и зашифрован
function Entry($path) {
  if ($in.u) {
    $auth = [DirectoryServices.AuthenticationTypes]::Secure -bor [DirectoryServices.AuthenticationTypes]::Signing -bor [DirectoryServices.AuthenticationTypes]::Sealing
    return New-Object DirectoryServices.DirectoryEntry($path, [string]$in.u, [string]$in.p, $auth)
  }
  return [adsi]$path
}
"""

_AD_PS_FIND = r"""
try {
  $dom = [string](Entry 'LDAP://RootDSE').Properties['defaultNamingContext'][0]
  $s = New-Object DirectoryServices.DirectorySearcher((Entry ("LDAP://" + $dom)))
  $s.PageSize = 100; $s.SizeLimit = 30
  foreach ($p in $in.props) { [void]$s.PropertiesToLoad.Add($p) }
  $base = '(&(objectCategory=person)(objectClass=user)'
  $s.Filter = $base + '(|(sAMAccountName=' + $in.q + ')(userPrincipalName=' + $in.q + ')(mail=' + $in.q + ')))'
  $found = @($s.FindAll())
  $how = 'exact'
  if ($found.Count -eq 0) { $s.Filter = $base + '(anr=' + $in.q + '))'; $found = @($s.FindAll()); $how = 'anr' }
  $list = @()
  foreach ($r in $found) { $list += ,(Pack $r $in.props) }
  $extra = @{}
  if ($list.Count -eq 1) {
    $b = New-Object DirectoryServices.DirectorySearcher((Entry ("LDAP://" + (Esc $list[0].distinguishedName))))
    $b.SearchScope = 'Base'
    foreach ($p in @('msDS-UserPasswordExpiryTimeComputed', 'msDS-User-Account-Control-Computed')) { [void]$b.PropertiesToLoad.Add($p) }
    $one = $b.FindOne()
    if ($one) { foreach ($p in @('msDS-UserPasswordExpiryTimeComputed', 'msDS-User-Account-Control-Computed')) {
      $v = $one.Properties[$p.ToLower()]; if ($v -and $v.Count) { $extra[$p] = [string]$v[0] } } }
    if ($list[0].manager) {
      try { $m = Entry ("LDAP://" + (Esc $list[0].manager)); $extra['managerName'] = [string]$m.Properties['displayName'][0]
            $extra['managerLogin'] = [string]$m.Properties['sAMAccountName'][0] } catch {}
    }
  }
  @{ ok = $true; how = $how; domain = [string]$dom; users = $list; extra = $extra } | ConvertTo-Json -Depth 5 -Compress
} catch {
  @{ ok = $false; err = $_.Exception.Message; hr = $_.Exception.HResult } | ConvertTo-Json -Compress
}
"""

_AD_PS_SETPWD = r"""
try {
  $u = Entry ("LDAP://" + (Esc $in.dn))
  if ([string]$u.Properties['sAMAccountName'][0] -ne [string]$in.login) { throw 'учётка в AD не совпала с выбранной' }
  try { $u.Invoke('SetPassword', [string]$in.pwd) }
  catch { if ($_.Exception.InnerException) { throw $_.Exception.InnerException } else { throw } }
  if ($in.must) { $u.Properties['pwdLastSet'].Value = 0; $u.CommitChanges() }
  @{ ok = $true } | ConvertTo-Json -Compress
} catch {
  @{ ok = $false; err = $_.Exception.Message; hr = $_.Exception.HResult } | ConvertTo-Json -Compress
}
"""


_AD_PS_WHOAMI = r"""
try {
  $root = Entry 'LDAP://RootDSE'
  $dom = [string]$root.Properties['defaultNamingContext'][0]
  $dc = [string]$root.Properties['dnsHostName'][0]
  [void](Entry ("LDAP://" + $dom)).NativeObject          # реальный вход: неверный пароль упадёт здесь
  @{ ok = $true; domain = $dom; dc = $dc } | ConvertTo-Json -Compress
} catch {
  @{ ok = $false; err = $_.Exception.Message; hr = $_.Exception.HResult } | ConvertTo-Json -Compress
}
"""


class AdError(Exception):
    pass


def _ad_run(script, data, timeout=40):
    """PowerShell: скрипт — через -EncodedCommand (без секретов), данные — JSON через stdin.
    JSON только из ASCII (кириллица — \\uXXXX), поэтому кодировка консоли не важна."""
    import base64
    if os.name != "nt":
        raise AdError("работа с AD доступна только в Windows")
    enc = base64.b64encode((_AD_PS_HEAD + script).encode("utf-16-le")).decode("ascii")
    try:
        p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                            "-EncodedCommand", enc],
                           input=json.dumps(data, ensure_ascii=True).encode("ascii"),
                           capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        raise AdError("AD не ответил за %d с" % timeout)
    except FileNotFoundError:
        raise AdError("не найден PowerShell")
    out = p.stdout.decode("utf-8", "replace").strip().lstrip("\ufeff")
    line = next((l for l in reversed(out.splitlines()) if l.strip().startswith("{")), "")
    if not line:
        err = p.stderr.decode("cp866", "replace").strip()
        raise AdError((err or out or "PowerShell ничего не ответил")[-400:])
    try:
        return json.loads(line)
    except ValueError:
        raise AdError("непонятный ответ PowerShell: %s" % line[:200])


def ad_ldap_escape(s):
    """Экранирование значения для LDAP-фильтра (RFC 4515) — защита от подстановки в запрос."""
    out = []
    for ch in str(s):
        if ch in "\\*()\x00":
            out.append("\\%02x" % ord(ch))
        else:
            out.append(ch)
    return "".join(out)


def _ad_err_text(r):
    hr = r.get("hr")
    msg = str(r.get("err") or "")
    try:
        hx = "%08X" % (int(hr) & 0xFFFFFFFF)
    except (TypeError, ValueError):
        hx = ""
    if hx in ("8007052E", "80070056") or "user name or password is incorrect" in msg.lower() \
            or "неверное имя пользователя или пароль" in msg.lower():
        return "Неверный логин или пароль админской учётки."
    if hx in ("80070775",) or "account is currently locked" in msg.lower():
        return "Админская учётка заблокирована."
    if hx in ("80070532", "80070773"):
        return "У админской учётки истёк пароль — смени его и впиши новый."
    if hx == "800708C5" or "password does not meet" in msg.lower() or "требованиям политики" in msg.lower():
        return "Пароль не подходит под правила домена: длина, сложность или он уже был недавно."
    if hx in ("80070005", "80072098") or "access is denied" in msg.lower() or "отказано в доступе" in msg.lower():
        return "Нет прав менять пароль этой учётки."
    if hx in ("8007054B", "8007203A") or "server is not operational" in msg.lower() or "сервер не работает" in msg.lower():
        return "Контроллер домена недоступен — ПК в домене и есть ли сеть?"
    return msg.strip() or "ошибка %s" % (hx or hr)


def ad_creds(cfg):
    """(логин, пароль) админской учётки, если она включена; иначе ('', '') — своя учётка Windows."""
    cfg = cfg or {}
    if not cfg.get("ad_use_admin") or not cfg.get("ad_admin_login"):
        return "", ""
    pwd = _AD_SESSION_PWD[0] or _diag_unprotect(cfg.get("ad_admin_pwd", ""))
    return (cfg.get("ad_admin_login", ""), pwd) if pwd else ("", "")


_AD_SESSION_PWD = [""]          # если DPAPI недоступен — пароль только в памяти до выхода


def ad_store_admin(cfg, login, pwd):
    """Сохраняет админскую учётку: пароль — только через DPAPI (расшифрует лишь этот
    пользователь Windows на этом ПК). Без DPAPI пароль в файл не пишется — живёт до выхода."""
    cfg["ad_admin_login"] = login.strip()
    enc = _diag_protect(pwd) if pwd else ""
    if enc.startswith("plain:"):
        _AD_SESSION_PWD[0] = pwd
        cfg["ad_admin_pwd"] = ""
        return False
    _AD_SESSION_PWD[0] = ""
    cfg["ad_admin_pwd"] = enc
    return True


def ad_check_creds(login, pwd):
    r = _ad_run(_AD_PS_WHOAMI, {"u": login, "p": pwd})
    if not r.get("ok"):
        raise AdError(_ad_err_text(r))
    return r


def ad_find(query, creds=("", "")):
    """{'how': 'exact'|'anr', 'users': [...], 'extra': {...}} — один пользователь или список похожих."""
    q = (query or "").strip()
    if "\\" in q:                                    # KARI\d.pavlov → d.pavlov
        q = q.split("\\")[-1]
    if not q:
        raise AdError("введи логин, ФИО или почту")
    r = _ad_run(_AD_PS_FIND, {"q": ad_ldap_escape(q), "props": AD_PROPS, "u": creds[0], "p": creds[1]})
    if not r.get("ok"):
        raise AdError(_ad_err_text(r))
    users = r.get("users") or []
    if isinstance(users, dict):                      # ConvertTo-Json сворачивает список из одного
        users = [users]
    for u in users:
        if isinstance(u.get("memberOf"), str):
            u["memberOf"] = [u["memberOf"]]
    r["users"] = users
    return r


def ad_set_password(login, dn, pwd, must_change, creds=("", "")):
    r = _ad_run(_AD_PS_SETPWD, {"login": login, "dn": dn, "pwd": pwd, "must": bool(must_change),
                                "u": creds[0], "p": creds[1]})
    if not r.get("ok"):
        raise AdError(_ad_err_text(r))
    return True


# ── разбор значений AD ──────────────────────────────────────────────────
_AD_NEVER = (0, 0x7FFFFFFFFFFFFFFF)


def ad_filetime(v):
    """Время AD (100-нс с 1601 г., UTC) → локальный datetime или None."""
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    if n in _AD_NEVER or n < 0:
        return None
    try:
        utc = datetime(1601, 1, 1) + timedelta(microseconds=n // 10)
        return utc + (datetime.now() - datetime.utcnow())
    except OverflowError:
        return None


def ad_iso(v):
    try:
        d = datetime.strptime(str(v)[:19], "%Y-%m-%dT%H:%M:%S")
        return d + (datetime.now() - datetime.utcnow())
    except ValueError:
        return None


def ad_cn(dn):
    """CN=Павлов Данил,OU=IT,DC=kari,DC=local → Павлов Данил"""
    s = str(dn or "")
    m = re.match(r"\s*CN=((?:\\.|[^,])+)", s, re.I)
    return re.sub(r"\\(.)", r"\1", m.group(1)) if m else s


def ad_ou_path(dn):
    """OU через «›» от корня: kari.local › Магазины › Урал"""
    parts = re.split(r"(?<!\\),", str(dn or ""))
    ous = [re.sub(r"\\(.)", r"\1", p.split("=", 1)[1]) for p in parts if p.strip().upper().startswith("OU=")]
    dcs = [p.split("=", 1)[1] for p in parts if p.strip().upper().startswith("DC=")]
    return " › ".join([".".join(dcs)] + list(reversed(ous))) if dcs else " › ".join(reversed(ous))


def ad_user_view(u, extra=None):
    """Сводка для окна: всё уже в понятном виде."""
    extra = extra or {}
    uac = int(u.get("userAccountControl") or 0)
    uacc = int(extra.get("msDS-User-Account-Control-Computed") or 0)
    lock_t = ad_filetime(u.get("lockoutTime"))
    locked = bool(uacc & 0x10) if "msDS-User-Account-Control-Computed" in extra else bool(lock_t)
    exp_raw = extra.get("msDS-UserPasswordExpiryTimeComputed")
    pwd_never = bool(uac & 0x10000)
    pwd_set = ad_filetime(u.get("pwdLastSet"))
    must_change = str(u.get("pwdLastSet", "")) == "0"
    pwd_exp = None if pwd_never or exp_raw is None else ad_filetime(exp_raw)
    return {
        "login": u.get("sAMAccountName", ""),
        "upn": u.get("userPrincipalName", ""),
        "name": u.get("displayName") or " ".join(x for x in (u.get("sn"), u.get("givenName")) if x),
        "title": u.get("title", ""), "department": u.get("department", ""), "company": u.get("company", ""),
        "mail": u.get("mail", ""),
        "phone": ", ".join(x for x in (u.get("telephoneNumber"), u.get("ipPhone"), u.get("mobile")) if x),
        "office": u.get("physicalDeliveryOfficeName", ""), "description": u.get("description", ""),
        "employee_id": u.get("employeeID", ""),
        "dn": u.get("distinguishedName", ""), "ou": ad_ou_path(u.get("distinguishedName", "")),
        "disabled": bool(uac & 0x2), "locked": locked, "lock_time": lock_t,
        "pwd_never": pwd_never, "must_change": must_change, "pwd_set": pwd_set, "pwd_exp": pwd_exp,
        "pwd_expired": bool(uacc & 0x800000) or (pwd_exp is not None and pwd_exp < datetime.now()),
        "acc_exp": ad_filetime(u.get("accountExpires")),
        "last_logon": ad_filetime(u.get("lastLogonTimestamp")),
        "bad_count": int(u.get("badPwdCount") or 0), "bad_time": ad_filetime(u.get("badPasswordTime")),
        "groups": sorted((ad_cn(g) for g in (u.get("memberOf") or [])), key=str.lower),
        "manager": extra.get("managerName") or ad_cn(u.get("manager", "")),
        "manager_login": extra.get("managerLogin", ""),
        "created": ad_iso(u.get("whenCreated")), "changed": ad_iso(u.get("whenChanged")),
    }


# ── пароль ──────────────────────────────────────────────────────────────
AD_GEN_DEFAULT = {"length": 14, "upper": True, "lower": True, "digits": True, "special": False,
                  "special_chars": "!@#$%&*?+=", "no_ambiguous": True, "dashes": True}


def ad_gen_opts(cfg):
    o = dict(AD_GEN_DEFAULT)
    o.update({k: v for k, v in ((cfg or {}).get("ad_pwd_gen") or {}).items() if k in AD_GEN_DEFAULT})
    try:
        o["length"] = max(6, min(32, int(o["length"])))
    except (TypeError, ValueError):
        o["length"] = AD_GEN_DEFAULT["length"]
    return o


def ad_gen_password(opts=None):
    """Случайный пароль по настройкам: длина, какие символы, без похожих (0/O, 1/l/I),
    дефисы через каждые 4 знака (легче продиктовать — дефис считается спецсимволом).
    Из каждого выбранного вида — минимум один символ."""
    import random as _rnd
    rnd = _rnd.SystemRandom()                 # os.urandom — криптостойко (модуль есть в любом ядре MAoS)
    o = dict(AD_GEN_DEFAULT, **(opts or {}))
    n = max(6, min(32, int(o.get("length") or 14)))
    amb = set("0O1lI|`'\"") if o.get("no_ambiguous", True) else set()
    pools = []
    if o.get("upper", True):
        pools.append("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    if o.get("lower", True):
        pools.append("abcdefghijklmnopqrstuvwxyz")
    if o.get("digits", True):
        pools.append("0123456789")
    if o.get("special"):
        sp = "".join(ch for ch in dict.fromkeys(str(o.get("special_chars") or "")) if 32 < ord(ch) < 127 and not ch.isalnum())
        if sp:
            pools.append(sp)
    pools = ["".join(ch for ch in p if ch not in amb) for p in pools]
    pools = [p for p in pools if p]
    if not pools:
        pools = ["abcdefghijkmnpqrstuvwxyz"]
    dash_pos = [i for i in range(4, n - 2, 5)] if o.get("dashes") else []   # «Abcd-efgh-…», не у самого конца
    body = n - len(dash_pos)
    if body < len(pools):                                # не влезает по одному каждого вида
        dash_pos, body = [], n
    chars = [rnd.choice(p) for p in pools]
    allc = "".join(pools)
    chars += [rnd.choice(allc) for _ in range(body - len(chars))]
    rnd.shuffle(chars)
    for i in dash_pos:
        chars.insert(i, "-")
    return "".join(chars[:n])


def ad_pwd_problems(pwd, login="", name=""):
    """Быстрая проверка до отправки в AD (окончательно решает сам домен)."""
    out = []
    if len(pwd) < 8:
        out.append("короче 8 символов")
    kinds = sum(bool(re.search(rx, pwd)) for rx in (r"[A-ZА-ЯЁ]", r"[a-zа-яё]", r"\d", r"[^\w\s]|_"))
    if kinds < 3:
        out.append("нужны хотя бы 3 вида: заглавные, строчные, цифры, символы")
    low = pwd.lower()
    if login and len(login) >= 3 and login.lower() in low:
        out.append("содержит логин")
    for part in re.split(r"\s+", name or ""):
        if len(part) >= 3 and part.lower() in low:
            out.append("содержит часть ФИО")
            break
    if re.search(r"[А-Яа-яЁё]", pwd):
        out.append("русские буквы — пользователь может не набрать их на входе")
    return out


# ── журнал смен паролей (без самих паролей) ─────────────────────────────
def ad_journal_add(rec):
    import getpass
    rec = dict(rec, t=datetime.now().strftime("%Y-%m-%d %H:%M:%S"), who=getpass.getuser())
    line = json.dumps(rec, ensure_ascii=False)
    try:
        with open(AD_JOURNAL_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception as e:
        logging.warning("AD журнал: %s", e)
    try:                                             # копия для админа — на общую шару
        os.makedirs(AD_SHARE_JOURNAL_DIR, exist_ok=True)
        with open(os.path.join(AD_SHARE_JOURNAL_DIR, "%s.jsonl" % rec["who"]), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception as e:
        logging.debug("AD журнал на шаре: %s", e)
    logging.info("[AD] смена пароля %s (%s) под %s: %s%s", rec.get("login"), rec.get("name"),
                 rec.get("as") or "своей учёткой",
                 "успешно" if rec.get("ok") else "ошибка — %s" % rec.get("err"),
                 ", сменить при входе" if rec.get("must") else "")


def ad_journal_read(limit=30):
    try:
        with open(AD_JOURNAL_FILE, encoding="utf-8") as f:
            lines = f.readlines()[-limit:]
    except Exception:
        return []
    out = []
    for l in reversed(lines):
        try:
            out.append(json.loads(l))
        except ValueError:
            continue
    return out


class AdWorker(QObject):
    """Запрос к AD в фоне (PowerShell стартует ~1 с — окно не должно замирать)."""
    done = pyqtSignal(object, str)          # (результат, ошибка)

    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args

    def run(self):
        try:
            self.done.emit(self.fn(*self.args), "")
        except AdError as e:
            self.done.emit(None, str(e))
        except Exception as e:
            logging.warning("AD: %s", e)
            self.done.emit(None, "ошибка: %s" % e)
