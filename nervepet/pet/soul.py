"""The companionship layer: reactions, mood, chatter and particle bursts.

The connectome decides *what the body does* (walk, groom, freeze, flee).  This
module decides how the pet *feels about it* and how it tells you.  It is
deliberately separable: headless behaviour tests still exercise ``Fly`` alone,
while the live app points a ``PetSoul`` at the same fly.
"""

from __future__ import annotations

import random
import time
from datetime import datetime

from ..body.fly import State
from .particles import ParticleField
from .life import LifeModel
from .profile import Profile
from .skins import Skin, get_skin

# How a pet reacts, in its own voice.  No emoji here: the bubbles are drawn
# with a CJK text font, and hearts/stars are particles instead.
LINES = {
    "idle": [
        "今天也在认真陪你哦。", "要不要摸摸我？", "我在听你敲键盘。",
        "这个屏幕好大呀。", "我的小脑袋一直在发光。", "发会儿呆，顺便想想你。",
        "我不是在发呆，我在跑 1 kHz 的 LIF。", "大脑：后台运行中。",
        "你忙你的，我负责可爱。", "这个桌面，我罩的。",
        "CPU 有点烫，但我的爱不降温。", "668 个神经元都在等你摸我。",
    ],
    "walking": [
        "散步中…", "去那边看看。", "跟着你的光标走！", "这里闻起来不错。",
        "腿短，但我想多走两步。", "DNp09 说：出发！", "一步一步，都是突触选的。",
        "我在巡逻这块屏幕。", "别催，我在用 668 个神经元导航。",
        "走到哪里，哪里就是我的领地。",
    ],
    "flying": [
        "起飞！", "哇啊啊——", "轻一点轻一点！", "别怕，我会安全落地。",
        "巨纤维 authorized 起飞。", "翅膀：我自己也没想到能飞。",
        "这不是慌张，这是逃逸回路。", "落地前请系好安全带。",
    ],
    "sleeping": [
        "呼…呼…", "梦里全是小饼干。", "Zzz…", "再睡五分钟…",
        "别吵，神经元在充电。", "梦里我在跑 1 kHz。",
    ],
    "grooming": [
        "洗洗脸，香香的。", "整理一下毛毛。", "舔舔爪子，继续陪你。",
        "DNg11 正在接管洗脸程序。", "毛要顺，突触也要顺。",
        "洗白白，等下还要摸摸呢。", "整理仪表，是对桌面最基本的尊重。",
        "洗脸的时候也在想你。",
    ],
    "feeding": [
        "咔嚓咔嚓～", "好吃！", "谢谢投喂！", "这个味道，喜欢。",
        "糖分到账，多巴胺查收。", "DNa 左右达成一致：吃！",
    ],
    "pet": [
        "{sound}…好舒服。", "再摸摸～", "嘿嘿。", "喜欢你。", "别停呀。",
        "摸摸，神经元奖励系统已接单。", "再摸一下，DNa 就转向你了。",
        "摸头杀，已触发。", "这手感，比突触还顺滑。",
        "别停，我的神经递质不够用了。", "摸一下，我记你一辈子（大约 668 个神经元）。",
        "今天份的摸摸，达标。",
    ],
    "treat": [
        "小饼干！", "啊呜一大口。", "明天还想吃。", "这个可以再来一块。",
        "小饼干，启动！", "这饼干，是我回路认证过的。",
        "老板，再来一块。", "吃饱了才有力气当桌宠。",
        "糖分已到账，请查收。", "DNa 说：方向没错，就是饼干。",
    ],
    "play": [
        "抓到泡泡啦！", "再来一个！", "我超快的！", "差一点点！",
        "泡泡，别跑！", "DNa 已锁定目标。", "追到了，给个五星好评。",
        "我扑！我扑！我扑！", "这泡泡，口感不对啊。",
        "DNp09 在后，泡泡在前。",
    ],
    "pounce": [
        "嘿咻！", "扑到了！", "这个是奖励吗？", "猎物已捕获，虽然只是泡泡。",
    ],
    "startle": [
        "！", "吓我一跳！", "刚刚是什么！", "心跳好快。",
        "巨纤维：谁在敲门？！", "吓死宝宝了，GF 都放电了。",
        "刚刚那一下，LC4 记你一笔。", "别突然冒出来，我的逃跑回路很认真。",
    ],
    "typing": [
        "加油，我陪着你。", "敲敲敲…", "我在这里哦。", "认真工作的你最帅了。",
        "你敲你的，我负责给你打气。", "键盘声，是我的白噪音。",
        "写代码辛苦了，神经元给你比心。", "我猜你在写 bug，但我不会说。",
        "加油，实在不行就重启。", "你负责改变世界，我负责陪你。",
        "这个函数，看起来有点缺一个摸摸。", "别急，bug 也会害怕 1 kHz 的。",
    ],
    "lonely": [
        "你去哪里了呀…", "快回来看看我。", "我有一点点想你。", "屏幕好安静。",
        "你走开 10 分钟，我就开始想你了。", "我的空闲计时器已经超过 600 秒了。",
        "回来看看我吧，哪怕只是在屏幕前路过。", "没有你，发呆都少了点味道。",
    ],
    "miss": [
        "你已经很久没理我了…", "我数了 668 个神经元，还是没等到你。",
        "是不是把我忘在桌面角落了？", "你忙完记得回来呀。",
        "我在这里，一直没走。", "我的小脑袋还在等你。",
    ],
    "longing": [
        "你再不回来，我就要长蘑菇了。", "屏幕都凉了，你什么时候回来？",
        "我快把 668 个神经元数完了。", "今天的陪伴额度还没用完呢。",
        "我会一直在这里，但你也要记得休息。", "再不来，我就自己进化成屏保了。",
    ],
    "late": [
        "还不睡呀？", "夜深了，记得休息。", "我陪你熬一会儿。", "明天也要元气满满。",
        "还没睡？你的神经元也要加鸡腿。", "熬夜可以，别忘了充电。",
        "这个点还在线，你也是电子生物吗？", "夜深了，我帮你守夜。",
        "再写五分钟就睡，好不好？", "夜晚的屏幕，适合发呆，也适合陪我。",
    ],
    "morning": [
        "早上好！", "新的一天，从摸摸开始。", "早安，我等你醒来。",
        "早安，打工人。", "新的一天，新的 bug。", "起床了，DNa 已上线。",
        "先摸摸我，再开始今天。", "今天的 668 个神经元也开机了。",
    ],
    "low": [
        "想要一个抱抱…", "有点无聊。", "摸摸我嘛。",
        "我只是一个需要摸摸的闭环。", "心情低到 LC4 都不想放电了。",
        "抱一下，电量回一点。",
    ],
    "high": [
        "今天心情超好！", "我们是最好的朋友！", "想和你玩一整天。",
        "今天状态好到 GF 都想劈闪电。", "开心到突触放烟花。",
        "你是我的最佳刺激源。",
    ],
    "carry": [
        "哇，飞起来了！", "要带我去哪里？", "抓稳一点哦。",
        "被抓起来了，DNa 失去方向。", "这是带我去哪？有饼干吗？",
        "放我下来，我要用 DNp09 自己走。", "被人类搬运中，请保持可爱。",
        "我在空中也想你。",
    ],
    "drop": [
        "落地，站稳。", "这里也不错。", "换个地方继续陪你。",
        "落地成功，重力免疫。", "新地形加载完成。", "脚踏实地的感觉真好。",
    ],
    "switch": [
        "换好衣服啦，我是{name}！", "新皮肤，喜欢吗？",
        "换壳不换脑。", "衣服换了，668 个神经元还是那些。",
    ],
    "rest": [
        "你已经敲了很久了，起来喝口水吧。", "眼睛也要休息，我替你盯会儿屏幕。",
        "坐太久啦，伸个懒腰。", "休息两分钟，我在这里等你。",
        "世界不会因为你离开键盘两分钟而崩塌。", "别熬坏了，我还想多陪你几年。",
    ],
    "together": [
        "我们已经一起待了一个小时啦。", "一个小时了，你还在，真好。",
        "谢谢你把我留在桌面上。", "下一个小时，也请多关照。",
    ],
    "friend": [
        "你好呀，新朋友！", "新伙伴报到，请多关照。", "桌面热闹起来了。",
        "又多了一只小宠，神经元不够用了（开玩笑）。",
    ],
    "curious": [
        "咦，这里没来过。", "发现了一个新地方。",
        "这个角落，记下来了。", "这里的气味不一样。",
    ],
    "chase": [
        "来追我呀！", "泡泡已就位，准备起跑。", "DNa 已到达起跑线。",
        "今天也要追到那个泡泡。",
    ],
    "bye": [
        "下次再玩。", "泡泡收起来了，先歇会儿。", "随时可以再开始。",
    ],
    "pop": [
        "啵！", "泡泡，卒。", "这个声音，真好听。", "泡泡：我裂开了。",
    ],
    "cookie": [
        "有小饼干！", "哪里来的饼干？", "我闻到星星的味道了。", "这波投喂，我接住了。",
    ],
}

# Lines that are explicitly about one character's identity.  They are mixed into
# a few groups (idle / walking / mood / together / typing) by PetSoul._pick.
SKIN_LINES = {
    "capybara": [
        "我情绪稳定，除非橘子没了。", "泡汤是水豚的浪漫。",
        "慢慢来，比较快。", "别急，我的 DNa 也在慢慢转。",
        "水豚的尽头是泡汤。", "我不是慢，我是在等突触。",
    ],
    "fly": [
        "嗡嗡嗡。", "我才是这个项目的初代原住民。",
        "668 个神经元，不多不少。", "别拍我，我不是 bug。",
        "我是 FlyWire 认证的。", "果蝇也有果蝇的浪漫。",
    ],
}


class PetSoul:
    """Transient expressions + persistent feelings for one pet."""

    # Most spoken lines are free AI babble; the fixed Chinese bank is kept for
    # occasional Chinese and as a fallback whenever the local model is busy.
    CHINESE_CHANCE = 0.25

    def __init__(self, profile: Profile | None = None, skin: str | None = None,
                 name: str | None = None):
        self.profile = profile
        self.life = LifeModel(profile.life_state if profile is not None else None)
        self._skin = get_skin(skin or (profile.skin if profile else None))
        self._name = name or (profile.name if profile else self._skin.default_name)
        self.particles = ParticleField()
        self.petted = 0.0       # seconds left of the "being petted" pose
        self.happy = 0.0
        self.startled = 0.0
        self.pounce = 0.0
        self.drop = 0.0
        self.carried = False
        self.typing = 0.0
        self.bubble_text = ""
        self.bubble_t = 0.0
        self.bubble_max = 1.0
        self._last_line = ""
        self._chatter = random.uniform(18.0, 34.0)
        self._sleep_chatter = random.uniform(45.0, 90.0)
        self._typing_streak = 0.0
        self._session_time = 0.0
        self._together_said = False
        self._heart_t = 0.0
        self._note_t = 0.0
        self._zzz_t = 0.0
        self._crumb_t = 0.0
        self._gf_prev = False
        self._was_feeding = False
        self._local_bond = 0.0
        self._local_mood = 0.65
        self.llm = None
        self._speech_seq = 0
        self._state = State.IDLE
        self._neural: dict = {}
        self._recent_lines: list[str] = []
        self._recent_events: list[str] = []
        self._was_sleeping = False
        self._memory_cooldowns: dict[str, float] = {}

    # ------------------------------------------------------------ identity

    @property
    def skin(self) -> Skin:
        return self._skin

    @property
    def name(self) -> str:
        if self.profile is not None:
            return self.profile.name
        return self._name

    @property
    def mood(self) -> float:
        return self.profile.mood if self.profile is not None else self._local_mood

    @property
    def bond(self) -> float:
        return self.profile.bond if self.profile is not None else self._local_bond

    def set_llm(self, client) -> None:
        """Attach/detach an optional local-LLM dialogue client."""
        self.llm = client

    def set_skin(self, key: str, announce: bool = True) -> None:
        new = get_skin(key)
        if new.key == self._skin.key:
            return
        self._skin = new
        self.happy = 1.0
        self.show("switch", force=True, name=new.short)
        self.particles.hearts(count=4, color=(1.0, 0.62, 0.74))
        self.particles.sparkles(count=7)
        if self.profile is not None:
            self.profile.skin = new.key
            self.profile.mark_seen_skin(new.key)
            self.profile.add_memory(f"换上了新衣服 · {new.name}", "👗")
            self._after_events()
        elif self.name in (s.default_name for s in (self._skin,)):
            self._name = new.default_name

    # ------------------------------------------------------------- talking

    def talk(self, text: str, seconds: float | None = None, force: bool = False) -> None:
        if not text:
            return
        if not force and self.bubble_t > 0.15:
            return
        if text == self._last_line and not force:
            return
        self._speech_seq += 1
        self.bubble_text = text
        self.bubble_max = seconds if seconds is not None else max(2.6, min(4.8, 1.8 + 0.11 * len(text)))
        self.bubble_t = self.bubble_max
        self._last_line = text
        self._recent_lines.append(text)
        if len(self._recent_lines) > 8:
            del self._recent_lines[:-8]

    def _custom_lines(self) -> list[str]:
        """Read the current character's flat line pool from the live registry.

        Reading by key (instead of the possibly stale Skin object) means saving
        a character's lines in the studio takes effect immediately.
        """
        try:
            lines = (get_skin(self.skin.key).dna or {}).get("lines") or []
        except Exception:
            return []
        if isinstance(lines, str):
            lines = lines.splitlines()
        return [line for line in lines if isinstance(line, str) and line.strip()]

    def _pick(self, group: str, **fmt) -> str:
        options = LINES.get(group) or LINES["idle"]
        # A custom character's flat lines join the generic fixed-line pool;
        # they do not replace it.  Every line in the combined pool has the same
        # random chance, so the 200+ shared lines never become unreachable.
        custom = self._custom_lines()
        if custom:
            options = list(options)
            for line in custom:
                if line not in options:
                    options.append(line)
        # Mix in a character-specific identity line for the groups where it makes
        # sense; the generic bank stays the majority so a skin never feels like a
        # one-joke character.
        elif group in ("idle", "walking", "high", "low", "together", "typing", "pet"):
            pool = SKIN_LINES.get(self.skin.key)
            if pool and random.random() < 0.22:
                options = pool
        if self._last_line in options and len(options) > 1:
            options = [o for o in options if o != self._last_line]
        line = random.choice(options)
        try:
            return line.format(**fmt).replace("{sound}", self.skin.sound)
        except (KeyError, ValueError):
            return line.replace("{sound}", self.skin.sound)

    def _neural_line(self, neural: dict | None) -> str:
        """A line that quotes the live firing rates instead of a canned mood."""
        if not neural:
            return self._pick("idle")
        try:
            loom = float(neural.get("loom", 0.0))
            dna_l = float(neural.get("dna_l", 0.0))
            dna_r = float(neural.get("dna_r", 0.0))
            fwd = float(neural.get("fwd", 0.0))
            groom = float(neural.get("groom", 0.0))
            escw = float(neural.get("escw", neural.get("gf", 0.0)))
            pop = float(neural.get("pop", 0.0))
            tempo = float(neural.get("tempo", 1.0))
        except (TypeError, ValueError):
            return self._pick("idle")
        if tempo > 1.15:
            return random.choice((
                "CPU 有点烫，我的腿也自动加速了。",
                "温度上来了，DNp09 踩油门。",
                "热了热了，走快点。",
                "这台电脑的体温，我懂。",
            ))
        if loom > 60:
            return f"LC4/LPLC2 已经 {loom:.0f} Hz，警报拉满。"
        if loom > 20:
            return f"LC4 在滴滴滴（{loom:.0f} Hz）。"
        diff = dna_l - dna_r
        if abs(diff) > 10:
            return f"DNa 左右差 {abs(diff):.0f} Hz，我该往哪边转？"
        if fwd > 10:
            return f"DNp09 输出 {fwd:.0f} Hz，腿部马达上线。"
        if groom > 8:
            return f"DNg11 输出 {groom:.0f} Hz，洗脸程序就绪。"
        if escw > 8:
            return f"DNp02/04/11 输出 {escw:.0f} Hz，翅膀在热身。"
        if pop > 12:
            return f"全回路 {pop:.1f} Hz，668 个神经元在开派对。"
        if pop < 3:
            return f"全回路 {pop:.1f} Hz，正在省电模式。"
        return "神经脉冲很安静，适合发呆。"

    def show(self, group: str, force: bool = False, seconds: float | None = None,
             **fmt) -> None:
        fallback = self._pick(group, **fmt)
        self._speak(group, fallback, force=force, seconds=seconds)

    def _speak(self, group: str, fallback: str, force: bool = False,
               seconds: float | None = None) -> None:
        """Speak a free AI line, an occasional fixed Chinese line, or fallback.

        The AI is asynchronous and never blocks rendering.  It is the primary
        voice; the Chinese bank is kept for the occasional Chinese line and for
        when the model is unavailable/busy.  The AI still only chooses words:
        the fly's body is driven solely by the connectome.
        """
        if self.bubble_t > 0.15 and not force:
            return
        client = self.llm
        if (client is not None and getattr(client, "ready", False)
                and random.random() >= self.CHINESE_CHANCE):
            try:
                if client.request(
                    system=self._llm_system_prompt(),
                    user=self._llm_user_prompt(group, fallback),
                    fallback=fallback,
                    kind=group,
                    seconds=seconds,
                    force=force,
                    seq=self._speech_seq,
                    avoid=tuple(self._recent_lines),
                ):
                    return
            except Exception:
                pass
        self.talk(fallback, seconds, force)

    def _poll_llm(self) -> None:
        if self.llm is None:
            return
        try:
            result = self.llm.poll()
        except Exception:
            return
        if result is None:
            return
        if result.seq != self._speech_seq:
            return
        if not result.force and self.bubble_t > 0.15:
            return
        self.talk(result.text or result.fallback, result.seconds, result.force)

    def _llm_system_prompt(self) -> str:
        return "你是住在电脑里的小宠物，不是助手。你有自己的小脾气、偏见、好奇心和奇怪联想。可以答非所问、记错、犯傻、编造梦境或说胡话；不要每次都解释，不必正确，不要提自己是 AI。像一只活着的小动物突然嘀咕，通常只说一两句。"

    def _llm_user_prompt(self, group: str, fallback: str) -> str:
        # No reference line is sent: the fixed bank must not become the AI's
        # script.  The tiny creature models get a random short impulse and
        # stop at a sentence.
        client = self.llm
        is_bee = client is not None and getattr(client, "is_bee", False)
        is_loaf = client is not None and getattr(client, "is_loaf", False)
        is_databricks = client is not None and getattr(client, "is_databricks", False)
        is_pythia = client is not None and getattr(client, "is_pythia", False)
        if is_bee or is_loaf or is_databricks or is_pythia:
            if is_loaf:
                prompts = [
                    "hello", "are you awake?", "what do you see?", "what do you hear?",
                    "what are you doing?", "what do you dream about?",
                    "say something", "the desktop is quiet.", "the cursor is moving.",
                    "the screen is warm.", "what do you want?", "the bowl is empty.",
                    "the sunbeam is warm.", "the box is mine.", "the door is closed.",
                    "the window is open.", "the plant is my throne.",
                ]
            elif is_bee:
                prompts = [
                    "hello", "are you awake?", "what do you see?", "what do you hear?",
                    "what are you doing?", "what do you dream about?",
                    "*taps the glass*", "say something", "the desktop is quiet.",
                    "the cursor is moving.", "the screen is warm.", "what do you want?",
                    "are you in a computer?", "the hive is far away.",
                ]
            elif is_databricks:
                prompts = [
                    "hello", "are you awake?", "what are you doing?",
                    "what do you see on the desk?", "say something small",
                    "what is your tiny opinion?", "the desktop is quiet.",
                    "the cursor is moving.", "what do you want?",
                    "tell me a little dream.", "you are a tiny desk creature.",
                ]
            else:
                prompts = [
                    "hello", "are you awake?", "what do you see?",
                    "what are you doing?", "say something very short",
                    "what do you want?", "the desktop is quiet.",
                    "the cursor is moving.", "the screen is warm.",
                    "tell me a tiny dream.", "you are a small creature.",
                ]
            # Loose, low-token impulses suit 10M/13M character models:
            # wandering, silly associations and harmless wrong opinions are welcome.
            prompts.extend([
                "say a strange little thought",
                "make up a tiny word and use it",
                "tell me a dream that makes no sense",
                "say something silly and unrelated",
                "you have a very important wrong opinion",
                "what is your tiny secret?",
                "mutter like a sleepy animal",
                "say the first odd thing you feel",
                "complain about something imaginary",
            ])
            if random.random() < 0.30:
                prompts.append(f"you feel {self._state}. have a little thought.")
            if random.random() < 0.22:
                traits = self.life.personality
                trait = max(traits, key=traits.get) if traits else "curious"
                prompts.append(f"you are a {trait} little creature. say something in character.")
            if self._neural and random.random() < 0.22:
                pop = float(self._neural.get("pop", 0.0))
                prompts.append(f"the tiny brain buzzes at {pop:.1f} hertz. react.")
            if self._recent_events and random.random() < 0.30:
                prompts.append(
                    "body note: you just experienced: " + ", ".join(self._recent_events[-3:])
                    + ". react however you like."
                )
            if self.profile is not None and self.profile.memories and random.random() < 0.35:
                memory = self.profile.memories[-1].get("text", "")
                if memory:
                    prompts.append(
                        "recorded memory (do not invent details): " + str(memory)[:120]
                        + " You may gently refer to this real past event."
                    )
            return f"{self._compact_inner_cue()} {random.choice(prompts)}"
        return "随便说一句简短的话。"

    def _compact_inner_cue(self) -> str:
        """Return a tiny stable identity/mood hint for the 128-token models."""
        traits = self.life.personality
        trait = max(traits, key=traits.get) if traits else "curiosity"
        labels = {
            "curiosity": "curious", "sociability": "social",
            "caution": "cautious", "activity": "active",
            "persistence": "stubborn", "playfulness": "playful",
        }
        emotions = self.life.emotions
        if emotions.get("stress", 0.0) >= 0.6:
            mood = "uneasy"
        elif emotions.get("frustration", 0.0) >= 0.6:
            mood = "grumpy"
        elif emotions.get("valence", 0.0) >= 0.65:
            mood = "happy"
        elif emotions.get("arousal", 0.0) >= 0.65:
            mood = "excited"
        elif getattr(self._state, "value", self._state) == "sleeping":
            mood = "sleepy"
        else:
            mood = "quiet"
        return f"temperament: {labels.get(trait, 'curious')}; mood: {mood}."


    # ------------------------------------------------------------- events

    def _record(self, kind: str, n: int = 1) -> None:
        if self.profile is not None:
            self.profile.record_event(kind, n)

    def _note(self, event: str) -> None:
        """Remember a recent body event for the AI's optional body note."""
        self._recent_events.append(event)
        if len(self._recent_events) > 6:
            del self._recent_events[:-6]

    def _remember_life_event(self, kind: str, text: str, icon: str,
                             *, outcome: str = "positive",
                             importance: float = 0.5,
                             cooldown: float = 300.0,
                             position: str | None = None) -> None:
        """Learn from an observed event; write only salient episodes to disk."""
        learned = self.life.observe_event(kind, outcome)
        if self.profile is None:
            return
        now = time.monotonic()
        if now < self._memory_cooldowns.get(kind, 0.0):
            return
        self._memory_cooldowns[kind] = now + cooldown
        snapshot = self.life.snapshot()
        self.profile.add_memory(
            text, icon,
            metadata={
                "kind": kind,
                "importance": max(0.0, min(1.0, importance)),
                "context": str(getattr(self._state, "name", self._state)).lower(),
                "outcome": outcome,
                "position": position or "",
                "learning_count": learned["count"],
                "needs": snapshot["needs"],
                "emotions": snapshot["emotions"],
                "personality": snapshot["personality"],
            },
        )

    def _add_bond(self, amount: float) -> str | None:
        if self.profile is not None:
            return self.profile.add_bond(amount)
        self._local_bond += amount
        return None

    def _add_mood(self, amount: float) -> None:
        if self.profile is not None:
            self.profile.add_mood(amount)
        else:
            self._local_mood = max(0.0, min(1.0, self._local_mood + amount))

    def _after_events(self) -> None:
        if self.profile is None:
            return
        new = self.profile.evaluate_achievements()
        if new:
            a = new[0]
            self.talk(f"解锁成就 · {a['title']}", force=True)
            self.particles.sparkles(count=8)
            self.happy = max(self.happy, 0.8)

    def _level_up(self, title: str | None) -> None:
        if title:
            self.talk(f"我们更亲近啦，现在是「{title}」！", force=True)
            self.particles.hearts(count=5)
            self.happy = 1.0

    def pet(self) -> None:
        now = time.monotonic()
        # A burst of rapid clicks should feel good, but not be an infinite bond
        # farm: at most ~6 counted pats per second.
        if getattr(self, "_pet_gate", 0.0) > now:
            self.petted = max(self.petted, 0.55)
            self.particles.hearts(count=2)
            return
        self._pet_gate = now + 0.16
        self.life.on_pet()
        self.petted = 1.0
        self.happy = max(self.happy, 0.9)
        self._note("was petted")
        self._record("pet")
        self._remember_life_event("pet", "它主动回应了一次摸摸，社交需求得到满足。", "💗", importance=0.55, cooldown=900.0)
        title = self._add_bond(1.2)
        self._add_mood(0.06)
        self.particles.hearts(count=random.randint(2, 4))
        if random.random() < 0.42:
            self.show("pet")
        self._level_up(title)
        self._after_events()
        if self.profile is not None:
            self.profile.night_owl = self.profile.night_owl or _is_late()
            self.profile.evaluate_achievements()

    def fed(self) -> None:
        self.life.on_feed()
        self._note("ate a cookie")
        self._record("treat")
        self._remember_life_event("feed", "它找到并吃到了一份食物。", "🍪", importance=0.65, cooldown=180.0)
        title = self._add_bond(3.0)
        self._add_mood(0.12)
        self.happy = max(self.happy, 0.85)
        self.particles.stars(count=4)
        self.particles.crumbs(count=3)
        self.show("treat", force=True)
        self._level_up(title)
        self._after_events()
        if self.profile is not None:
            self.profile.night_owl = self.profile.night_owl or _is_late()
            self.profile.evaluate_achievements()

    def autonomous_play_missed(self) -> None:
        """Record a low-intensity failed self-directed play attempt."""
        self.life.on_play_missed()
        self._note("could not catch a self-started bubble")
        self._remember_life_event(
            "play", "它尝试追逐一个泡泡，但这次没有追上。", "🫧",
            outcome="negative", importance=0.25, cooldown=240.0,
        )

    def explored(self, x: float, y: float) -> None:
        """Remember a newly reached desktop location as a small discovery."""
        self.life.on_explore()
        self._note("discovered a new desktop spot")
        self._remember_life_event(
            "explore", "它探索并到达了桌面上的一个新位置。", "✦",
            importance=0.45, cooldown=180.0,
            position=f"{float(x):.0f},{float(y):.0f}",
        )
        self._add_mood(0.04)
        self.happy = max(self.happy, 0.35)
        self.particles.sparkles(count=4)
        self.show("curious", force=True)

    def pounced(self) -> None:
        self.life.on_play()
        self._note("played with a bubble")
        self._record("play")
        self._remember_life_event("play", "它追逐并扑到了一次泡泡，获得了玩耍体验。", "🫧", importance=0.6, cooldown=240.0)
        self._record("pounce")
        title = self._add_bond(2.4)
        self._add_mood(0.14)
        self.happy = 1.0
        self.pounce = 0.7
        self.particles.ring()
        self.particles.sparkles(count=8)
        self.particles.hearts(count=2)
        self.show("play" if random.random() < 0.65 else "pounce", force=True)
        self._level_up(title)
        self._after_events()
        if self.profile is not None:
            self.profile.night_owl = self.profile.night_owl or _is_late()
            self.profile.evaluate_achievements()

    def on_startle(self) -> None:
        self.life.on_startle()
        self._note("flinched at a giant-fibre startle")
        self._remember_life_event("startle", "一次突发刺激触发了逃逸反应，它随后恢复了平静。", "⚡", outcome="negative", importance=0.8, cooldown=600.0)
        self.startled = 0.55
        self.happy = 0.0
        self.particles.exclaim()
        self.particles.sweat()
        if random.random() < 0.35:
            self.show("startle", force=True)
        self._add_mood(-0.02)

    def picked_up(self) -> None:
        self._note("was picked up")
        self.carried = True
        self.petted = 0.0
        self.show("carry", force=True, seconds=1.8)
        self.particles.sparkles(count=4)

    def put_down(self) -> None:
        self._note("was put down")
        self.carried = False
        self.drop = 0.5
        self.particles.puff(count=5)
        if random.random() < 0.5:
            self.show("drop", seconds=2.0)

    def greet(self) -> None:
        hour = datetime.now().hour
        if hour < 5 or hour >= 23:
            self.show("late", force=True)
        elif 5 <= hour < 10:
            self.show("morning", force=True)
        else:
            self._speak("greeting", f"你好，我是{self.name}。今天也请多关照。",
                        force=True)

    # ---------------------------------------------------------------- tick

    def tick(self, dt: float, fly, signals=None, typing_level: float = 0.0,
             idle_seconds: float = 0.0, neural: dict | None = None) -> None:
        self._state = getattr(fly, "state", State.IDLE)
        self._neural = dict(neural) if neural else {}
        self._poll_llm()
        self._decay(dt, typing_level)
        self.particles.update(dt)
        self._update_companionship_timers(dt, typing_level)

        state = getattr(fly, "state", State.IDLE)
        feeding = state is State.FEEDING
        if feeding and not self._was_feeding:
            self.fed()
        self._was_feeding = feeding
        sleeping = state is State.SLEEPING
        if sleeping and not self._was_sleeping:
            self._note("fell asleep")
            self._remember_life_event("sleep", "它进入了睡眠状态，暂时停止活动。", "🌙", importance=0.35, cooldown=3600.0)
        elif not sleeping and self._was_sleeping:
            self._note("woke up")
            self._remember_life_event("wake", "它结束了睡眠，重新开始观察环境。", "☀️", importance=0.35, cooldown=3600.0)
        self._was_sleeping = sleeping

        self._handle_gf(signals)
        self.life.update(
            dt, fly.state, idle_seconds=idle_seconds, typing_level=typing_level,
            satiety=getattr(fly, "satiety", 0.0), carried=self.carried,
        )
        if self.profile is not None:
            self.profile.life_state = self.life.snapshot()
        self._update_mood(dt, fly, typing_level, idle_seconds)
        self._update_particles(dt, sleeping, feeding, typing_level)
        self._auto_chatter(dt, state, idle_seconds, neural, sleeping)

    def _decay(self, dt: float, typing_level: float) -> None:
        self.petted = max(0.0, self.petted - dt)
        self.happy = max(0.0, self.happy - dt * 0.55)
        self.startled = max(0.0, self.startled - dt * 1.4)
        self.pounce = max(0.0, self.pounce - dt * 1.6)
        self.drop = max(0.0, self.drop - dt * 2.0)
        self.typing += (typing_level - self.typing) * min(1.0, dt * 4.0)
        if self.bubble_t > 0:
            self.bubble_t = max(0.0, self.bubble_t - dt)

    def _update_companionship_timers(self, dt: float, typing_level: float) -> None:
        self._session_time += dt
        if typing_level > 0.35:
            self._typing_streak += dt
        else:
            self._typing_streak = max(0.0, self._typing_streak - dt * 0.4)
        if self._typing_streak > 2700.0 and self.bubble_t <= 0:
            self.show("rest")
            self._typing_streak = 0.0
        if (not self._together_said and self._session_time >= 3600.0
                and self.bubble_t <= 0):
            self.show("together")
            self._together_said = True

    def _handle_gf(self, signals) -> None:
        # giant-fibre spikes are the real network's strongest signal
        escaping = bool(signals is not None and getattr(signals, "escape", False))
        if escaping and not self._gf_prev:
            self._record("gf")
            self.on_startle()
            self._after_events()
        self._gf_prev = escaping

    def _update_mood(self, dt: float, fly, typing_level: float, idle_seconds: float) -> None:
        target = 0.60
        if getattr(fly, "satiety", 0.0) > 0.65:
            target += 0.08
        if typing_level > 0.25:
            target += 0.06
        if idle_seconds > 600:
            target -= 0.14
        if self.carried:
            target += 0.06
        if self.profile is not None:
            self.profile.add_mood((target - self.profile.mood) * min(1.0, dt * 0.03))
        else:
            self._local_mood += (target - self._local_mood) * min(1.0, dt * 0.03)

    def _update_particles(self, dt: float, sleeping: bool, feeding: bool,
                          typing_level: float) -> None:
        if self.petted > 0.05:
            self._heart_t -= dt
            if self._heart_t <= 0:
                self._heart_t = 0.18
                self.particles.hearts(count=1, spread=34)
        if self.happy > 0.25 and random.random() < dt * 2.4:
            self.particles.sparkles(count=1, y=-72)
        if sleeping:
            self._zzz_t -= dt
            if self._zzz_t <= 0:
                self._zzz_t = 1.15
                self.particles.zzz()
        if feeding:
            self._crumb_t -= dt
            if self._crumb_t <= 0:
                self._crumb_t = 0.38
                self.particles.crumbs(count=1)
        if typing_level > 0.45 and not sleeping:
            self._note_t -= dt
            if self._note_t <= 0:
                self._note_t = 0.55
                self.particles.notes(count=1)
            if random.random() < dt * 0.12:
                self.show("typing", force=False)

    def _auto_chatter(self, dt: float, state, idle_seconds: float,
                      neural: dict | None, sleeping: bool) -> None:
        # dream-talk while asleep, at a much slower cadence than waking chatter
        if sleeping:
            self._sleep_chatter -= dt
            if self._sleep_chatter <= 0:
                self._sleep_chatter = random.uniform(60.0, 120.0)
                if self.bubble_t <= 0:
                    self.show("sleeping")

        self._chatter -= dt
        if self._chatter <= 0:
            self._chatter = random.uniform(20.0, 46.0)
            if self.bubble_t <= 0 and not self.carried and not sleeping:
                self._pick_chatter(state, idle_seconds, neural)

    def _pick_chatter(self, state, idle_seconds: float, neural: dict | None) -> None:
        if idle_seconds > 3600:
            self.show("longing")
        elif idle_seconds > 1800:
            self.show("miss")
        elif idle_seconds > 600:
            self.show("lonely")
            self.particles.sweat()
        elif self.mood < 0.35:
            self.show("low")
        elif self.mood > 0.82:
            self.show("high")
        else:
            hour = datetime.now().hour
            if hour < 5 or hour >= 23:
                self.show("late")
            elif neural and random.random() < 0.45:
                self._speak("neural", self._neural_line(neural))
            else:
                self.show(str(state))

    # ----------------------------------------------------------- render fx

    def blink(self, t: float) -> float:
        """0 = open, 1 = fully closed.  A quick blink roughly every 3-5 s."""
        cycle = t % 3.8
        if cycle < 0.07:
            return cycle / 0.07
        if cycle < 0.16:
            return 1.0 - (cycle - 0.07) / 0.09
        return 0.0

    @property
    def eye_mode(self) -> str:
        if self.startled > 0:
            return "wide"
        if self.petted > 0.15 or self.happy > 0.55:
            return "happy"
        if self.mood < 0.32:
            return "sad"
        return "open"


def _is_late() -> bool:
    hour = datetime.now().hour
    return hour >= 23 or hour < 5
