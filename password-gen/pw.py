"""生成密码和口令，评估密码强度。内置保险箱仅供演示，非生产用途。"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import getpass
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import secrets
import string
import struct
import sys
import tempfile


DEFAULT_LENGTH = 20
DEFAULT_WORD_COUNT = 8
DEFAULT_SEPARATOR = "-"

# 1024 个不重复的四字母单词。固定词长使无分隔符的口令也能唯一拆分。
WORDLIST = tuple("""
able aces acid acre afar aged ages aims airy akin ally aloe alps alto ants apes
apex aqua arch arcs area arid arks arms army arts atom aunt aura auto avid away
awed axes axis axle baby back bags bait bake bald bale ball balm band bang bank
bare bark barn bars base bash bask bass bath bats bays bead beak beam bean bear
beat beds beef beep bees beet bell belt bend bent best beta bevy bike bill bind
bins bird bite blip blob blog blot blow blue blur boar boat body boil bold bolt
bond bone bony book boom boot born boss bowl boys brag bran bray brew brim brow
buck buds buff bugs bulb bulk bull bump bunk buoy burn burr bush busy buzz byte
cabs cafe cage cake calf call calm camp cane cape caps card care carp cars cart
case cash cask cast cats cave cell chat chef chew chin chip chop chow city clam
clan clap claw clay clef clip clog clop club clue coal coat coax coda code coil
coin cola cold colt comb come cone cook cool coop copy cord core cork corn cost
cove cozy crab cram crew crib crop crow cube cubs cups curb curd cure curl cusp
cute cuts cyan dads dais damp dare dark dart dash data date dawn days daze deal
dean dear deck deed deep deer deli dell dent desk dial dice diet dill dime dine
dips dirt dish disk diva dive dock dogs doll dome done door dose dots dove down
doze draw drew drip drop drum dual duck duet dull dune dusk dust duty dyed each
earl earn ears ease east easy eats echo edge edgy edit eels eggs elms else emit
ends epic euro even ever exam exit expo eyes face fact fade fail fair fall fame
fang fans fare farm fast fate fawn feed feel feet felt fend fern figs file fill
film find fine fins fire firm fish fist five flag flap flat flax flea flew flex
flip flow foam foil fold folk font food foot ford fork form four free fret frog
fuel full fund furs fury fuse fuss gain gale game gaps gasp gate gaze gear geek
gems gift gigs girl gist give glad glee glow glue goal goat goes gold golf gong
good gown grab gray grid grin grip grit grow grub gulf gull gulp gums gush gust
guys gyms hail hair half hall halo hand hang hard hare harp hats have hawk head
heal heap hear heat heel held help herb herd hero hide high hike hill hint hiss
hive hold hole home honk hood hoof hook hoop hope hops horn hose host hour howl
huge hugs hula hunt hush huts hymn ibex ibis iced icon idea idle inch inks into
ions iris iron isle item jack jade jams jars jaws jazz jeep jest jets jive jobs
join joke jolt judo jugs july jump june jury just kale keel keen keep keys kick
kids kiln kilt kind king kiss kite kiwi knee knit knob knot know labs lace lack
lady lake lamb lamp land lane lark last late lava lawn lazy lead leaf lean leap
leek left legs lens less lids life lift like lily lime line link lion lips list
live load loaf loan lock loft logo logs lone long look loom loop loot lose loss
lost loud love luck lull lump lung lure lush lute lynx made mail main make mall
malt mama mane many maps mare mark mask mass mast mate math mayo maze meal mean
meat meet melt memo menu mesa mesh mice mild mile milk mill mind mine mini mint
miss mist mitt moat mode mole monk mood moon more moss most moth move much mugs
mule muse must mute myth nail name navy near neat neck need neon nest nets news
newt next nice nine node nods noon nose note noun nuts oaks oars oath oats obey
odds oils oily okay omit once only onto onyx opal open orca ours oval oven over
owls owns oxen pace pack pact pads page paid pail pair pale palm pans park part
past path pave pawn paws peak pear peas peck peel peep peer pens pest pets pick
pier pies pile pill pine ping pink pins pipe pits plan play plot plow plug plum
plus pods poem poet poke pole pond pony pool pork port pose post pots pour pout
pray prey puff pugs pull pulp puma pump pure push quad quay quit quiz race rack
raft rail rain rake ramp rank rare rate rats rays read real rear reds reed reef
reel rent rest rice rich ride ring ripe rise risk road roam roar robe rock rods
role roll roof rook room rope rose rows ruby rugs rule rune rush rust sack safe
sage sail sale salt same sand save saws scan scar seal seam seat seed seek seem
seen self sell send sent shed ship shoe shop shot show shut side sift sigh sign
silk sing sink site size skin skip skis slim slip slot slow snap snip snow snug
soap sock soda sofa soft soil sold sole solo some song soon soot sort soul soup
sour spin spot spun star stay stem step stew stir stop suit sums sung sure surf
swam swan swap swim tack taco tags tail take tale talk tall tank tape taps tarp
tart task taxi teal team tear tell tent term test text thin tide tidy tile time
tint tiny tips tire toad toes tofu told tone tons tool torn toss tote tour town
toys tram trap tray tree trim trio trip true tube tuna tune turf turn twig twin
type undo unit upon urge used user uses vale vans vase vast veil vein vent vest
vibe view vine visa void vote wait wake walk wall wand want warm wash wasp wave
wavy ways weak wear webs week weld well west wick wide wife wild will wind wine
wing wink wipe wire wise wish wolf wood wool word work worm worn wrap wren yams
yard yarn yawn yeah year yell yeti yoga yoke yolk zero zest zinc zips zone zoom
""".split())
WORD_SET = frozenset(WORDLIST)

COMMON_PASSWORDS = {
    "123456", "12345678", "123456789", "123123", "111111", "000000",
    "abc123", "123abc", "password", "passwd", "pass", "admin", "root",
    "qwerty", "qwertyuiop", "qwerty123", "qwe123", "asdfgh", "1qaz2wsx",
    "letmein", "welcome", "iloveyou", "woaini", "monkey", "dragon",
    "football", "sunshine", "login", "master", "changeme", "default",
}
SUBSTITUTIONS = str.maketrans({"@": "a", "0": "o", "3": "e", "4": "a", "$": "s"})
SEQUENCES = (string.ascii_lowercase, "01234567890", "qwertyuiopasdfghjklzxcvbnm")


@dataclass(frozen=True)
class PasswordStrength:
    entropy_bits: float
    level: str
    reason: str = ""
    assumption: str = "假设字符独立且等概率"


def generate_password(
    length: int = DEFAULT_LENGTH,
    *,
    lower: bool = True,
    upper: bool = True,
    digits: bool = True,
    symbols: bool = True,
) -> str:
    """生成指定长度的密码，每种启用的字符至少出现一次。"""
    groups = []
    if lower:
        groups.append(string.ascii_lowercase)
    if upper:
        groups.append(string.ascii_uppercase)
    if digits:
        groups.append(string.digits)
    if symbols:
        groups.append(string.punctuation)

    if not groups:
        raise ValueError("至少要启用一类字符")
    if length < len(groups):
        raise ValueError(f"当前字符集要求密码长度至少为 {len(groups)}")

    alphabet = "".join(groups)
    # 整串重新抽样，让所有满足要求的密码等概率出现。
    while True:
        password = "".join(secrets.choice(alphabet) for _ in range(length))
        if all(any(char in group for char in password) for group in groups):
            return password


def generate_passphrase(
    word_count: int = DEFAULT_WORD_COUNT, separator: str = DEFAULT_SEPARATOR
) -> str:
    """从内置词表独立抽词，允许同一个词出现多次。"""
    if word_count < 1:
        raise ValueError("单词数必须是正整数")
    if not separator.isprintable() or re.search("[a-z]", separator):
        raise ValueError("分隔符须为不含小写英文字母的可打印字符，也可以为空")
    return separator.join(secrets.choice(WORDLIST) for _ in range(word_count))


def _passphrase_words(password: str) -> list[str]:
    """识别内置词表生成的口令，包括空分隔符。"""
    if password in WORD_SET:
        return [password]
    match = re.match(r"[a-z]{4}([^a-z]*)[a-z]{4}", password)
    if not match:
        return []
    separator = match.group(1)
    if separator:
        words = password.split(separator)
    else:
        words = [password[i:i + 4] for i in range(0, len(password), 4)]
    return words if all(word in WORD_SET for word in words) else []


def _character_entropy(password: str) -> float:
    """按字符独立、均匀抽取的假设估算熵，无法从单个密码推断真实熵。"""
    if not password:
        return 0.0
    remaining = set(password)
    pool_size = 0
    for group in (
        string.ascii_lowercase, string.ascii_uppercase, string.digits, string.punctuation
    ):
        if not remaining.isdisjoint(group):
            pool_size += len(group)
            remaining.difference_update(group)
    # 空格、汉字等只计入实际出现的不同字符，避免把整个 Unicode 范围算入。
    pool_size += len(remaining)
    return len(password) * math.log2(pool_size)


def weak_pattern(password: str) -> str:
    """仅在检测常见模式时忽略大小写和外围空白。"""
    text = password.strip().casefold()
    if not text:
        return "密码为空或只有空白字符"
    core = text.strip(string.punctuation)
    stem = core.strip(string.digits + string.punctuation)
    if (
        core in COMMON_PASSWORDS
        or stem in COMMON_PASSWORDS
        or stem.translate(SUBSTITUTIONS) in COMMON_PASSWORDS
    ):
        return "命中常见弱密码或其简单变体"
    # 同时检查原串和去掉两端数字、标点后的部分。
    for candidate in (text, core, stem):
        if len(candidate) < 4:
            continue
        if candidate in (candidate * 2)[1:-1]:
            return "相同字符或片段重复出现"
        if any(candidate in row or candidate in row[::-1] for row in SEQUENCES):
            return "连续的字母、数字或键盘序列"
    return ""


def evaluate_password(password: str) -> PasswordStrength:
    """常见弱密码模式优先于按估算熵划分的等级。"""
    words = _passphrase_words(password)
    if words:
        bits = len(words) * math.log2(len(WORDLIST))
        assumption = f"假设从 {len(WORDLIST)} 个词中独立等概率抽取 {len(words)} 次"
        # 固定分隔符不增加熵，去掉它才能识别整个词组的循环重复。
        reason = weak_pattern("".join(words))
    else:
        bits = _character_entropy(password)
        assumption = "假设字符独立且等概率"
        reason = weak_pattern(password)
    if reason or bits < 50:
        level = "弱"
        reason = reason or "估算熵低于 50 bits"
    else:
        level = "中等" if bits < 80 else "强"
    return PasswordStrength(bits, level, reason, assumption)


def calculate_entropy(password: str) -> float:
    """识别内置词表口令，其他输入按字符集估算熵。"""
    return evaluate_password(password).entropy_bits


VAULT_WARNING = "保险箱仅供演示，非生产用途。请勿存放真实凭据。"
DEFAULT_VAULT = "~/.pw-vault"

# PWV1 固定密钥派生参数。文件依次存放版本、盐、随机数、密文和认证标签。
_VAULT_VERSION = b"PWV1"
_VAULT_HEADER = struct.Struct(">4s16s16s")
_TAG_SIZE = hashlib.sha256().digest_size


def _vault_keys(master_password: str, salt: bytes) -> tuple[bytes, bytes]:
    material = hashlib.pbkdf2_hmac(
        "sha512", master_password.encode("utf-8"), salt, 210_000, dklen=64
    )
    return material[:32], material[32:]


def _xor_stream(data: bytes, key: bytes, nonce: bytes) -> bytes:
    """演示用的自定义流加密。每次写入必须使用新的随机数。"""
    stream = hashlib.shake_256(key + nonce).digest(len(data))
    return bytes(a ^ b for a, b in zip(data, stream))


def _read_vault(path: Path) -> bytes | None:
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("保险箱路径必须是普通文件，不能是符号链接")
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _write_vault(path: Path, encrypted: bytes) -> None:
    # 临时文件只写密文，在同一目录内替换，避免写入中断损坏原文件。
    tmp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with tmp:
            tmp.write(encrypted)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


class DemoVault:
    """单用户本地演示保险箱。自定义加密格式未经审计，禁止用于生产。"""

    def __init__(self, path: Path, master_password: str, *, create: bool = False):
        if not master_password.strip():
            raise ValueError("主密码不能为空")
        self.path = Path(path)
        blob = _read_vault(self.path)
        self._snapshot = blob
        if blob is None:
            if not create:
                raise ValueError("保险箱文件不存在")
            self._salt = secrets.token_bytes(16)
            self._enc_key, self._mac_key = _vault_keys(master_password, self._salt)
            self._entries = {}
            return

        if len(blob) < _VAULT_HEADER.size + _TAG_SIZE:
            raise ValueError("保险箱文件不完整")
        version, self._salt, nonce = _VAULT_HEADER.unpack_from(blob)
        if version != _VAULT_VERSION:
            raise ValueError("无法识别保险箱文件格式或版本")
        self._enc_key, self._mac_key = _vault_keys(master_password, self._salt)
        body, tag = blob[:-_TAG_SIZE], blob[-_TAG_SIZE:]
        expected = hmac.digest(self._mac_key, body, "sha256")
        if not hmac.compare_digest(tag, expected):
            raise ValueError("主密码错误或保险箱文件已损坏")

        # 完整性验证通过后才解密、解析条目。
        plaintext = _xor_stream(body[_VAULT_HEADER.size:], self._enc_key, nonce)
        try:
            entries = json.loads(plaintext.decode("utf-8"))
        except ValueError:
            raise ValueError("保险箱内容格式错误") from None
        if not isinstance(entries, dict) or not all(isinstance(v, str) for v in entries.values()):
            raise ValueError("保险箱条目格式错误")
        self._entries = entries

    def set(self, name: str, value: str) -> None:
        """新增或更新条目，只在保存成功后更新内存中的内容。"""
        if not isinstance(name, str) or not name.strip() or not name.isprintable():
            raise ValueError("条目名不能为空或包含控制字符")
        if not isinstance(value, str) or not value:
            raise ValueError("条目值必须是非空文本")
        entries = {**self._entries, name: value}
        plaintext = json.dumps(entries, ensure_ascii=False).encode("utf-8")
        nonce = secrets.token_bytes(16)
        header = _VAULT_HEADER.pack(_VAULT_VERSION, self._salt, nonce)
        body = header + _xor_stream(plaintext, self._enc_key, nonce)
        tag = hmac.digest(self._mac_key, body, "sha256")
        # 拒绝覆盖解锁后已被修改的文件。这里没有跨进程写锁。
        if _read_vault(self.path) != self._snapshot:
            raise ValueError("保险箱文件已变更，请重新打开后再保存")
        blob = body + tag
        _write_vault(self.path, blob)
        self._snapshot = blob
        self._entries = entries

    def get(self, name: str) -> str:
        if name not in self._entries:
            raise ValueError("保险箱中没有该条目")
        return self._entries[name]

    def names(self) -> list[str]:
        return sorted(self._entries)


def _read_secret(prompt: str) -> str:
    return getpass.getpass(prompt) if sys.stdin.isatty() else input()


def _run_vault(path: Path, set_name: str | None, get_name: str | None) -> None:
    print(VAULT_WARNING, file=sys.stderr)
    master = _read_secret("请输入保险箱主密码：")
    vault = DemoVault(path, master, create=set_name is not None)
    if set_name is not None:
        if sys.stdin.isatty() and not path.exists():
            if _read_secret("请再次输入新主密码：") != master:
                raise ValueError("两次输入的主密码不一致")
        vault.set(set_name, _read_secret("请输入条目值："))
        print("条目已保存", file=sys.stderr)
    elif get_name is not None:
        print(vault.get(get_name))
    else:
        for name in vault.names():
            print(name)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成密码和口令、评估强度或存取本地保险箱条目。",
        epilog=VAULT_WARNING,
        argument_default=argparse.SUPPRESS,
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--check", action="store_true", default=False,
        help="隐藏输入待评估的密码，或从标准输入读取一行",
    )
    modes.add_argument(
        "--passphrase", action="store_true", default=False,
        help="从内置词表随机抽取英文单词，生成易记口令",
    )
    modes.add_argument("--vault-set", metavar="NAME", help="新增或更新条目，首次写入时创建保险箱")
    modes.add_argument("--vault-get", metavar="NAME", help="读取条目，将明文值输出到标准输出")
    modes.add_argument("--vault-list", action="store_true", help="解锁后列出条目名")
    parser.add_argument(
        "--vault-file", metavar="PATH", type=Path,
        help=f"指定本地保险箱文件（默认 {DEFAULT_VAULT}）",
    )
    phrase = parser.add_argument_group("易记口令选项（配合 --passphrase 使用）")
    phrase.add_argument(
        "-w", "--words", dest="word_count", type=int, metavar="N",
        help=f"单词数（默认 {DEFAULT_WORD_COUNT}，每词 10 bits）",
    )
    phrase.add_argument(
        "-s", "--separator", help=f"分隔符（默认 {DEFAULT_SEPARATOR}，可为空，不能含小写英文字母）",
    )
    chars = parser.add_argument_group("随机密码选项（每类启用的字符至少出现一次）")
    chars.add_argument(
        "-l", "--length", type=int, help=f"密码长度（默认 {DEFAULT_LENGTH}）",
    )
    chars.add_argument("--no-lower", dest="lower", action="store_false", help="排除小写字母")
    chars.add_argument("--no-upper", dest="upper", action="store_false", help="排除大写字母")
    chars.add_argument("--no-digits", dest="digits", action="store_false", help="排除数字")
    chars.add_argument("--no-symbols", dest="symbols", action="store_false", help="排除标点符号")
    options = vars(parser.parse_args())
    passphrase = options.pop("passphrase")
    check = options.pop("check")
    set_name = options.pop("vault_set", None)
    get_name = options.pop("vault_get", None)
    list_names = options.pop("vault_list", False)
    vault_file = options.pop("vault_file", None)
    if set_name is not None or get_name is not None or list_names:
        if options:
            parser.error("保险箱操作不能与密码生成选项同时使用")
        try:
            path = (vault_file or Path(DEFAULT_VAULT)).expanduser()
            _run_vault(path, set_name, get_name)
        except EOFError:
            parser.error("未读取到主密码或条目值")
        except (ValueError, OSError) as error:
            parser.error(str(error))
        return
    if vault_file is not None:
        parser.error("--vault-file 需要配合保险箱操作使用")
    if check:
        if options:
            parser.error("--check 不能与密码生成选项同时使用")
        try:
            password = _read_secret("请输入密码：")
        except EOFError:
            parser.error("未读取到密码")
        result = evaluate_password(password)
        print(f"强度 {result.level}")
        print(f"估算熵 {result.entropy_bits:.1f} bits（{result.assumption}）")
        if result.reason:
            print(f"原因 {result.reason}")
        return

    phrase_options = {"word_count", "separator"}
    if passphrase and options.keys() - phrase_options:
        parser.error("--passphrase 不能与随机密码选项同时使用")
    if not passphrase and options.keys() & phrase_options:
        parser.error("--words 和 --separator 需要配合 --passphrase 使用")
    try:
        generate = generate_passphrase if passphrase else generate_password
        password = generate(**options)
    except ValueError as error:
        parser.error(str(error))
    print(password)


if __name__ == "__main__":
    main()
