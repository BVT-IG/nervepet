"""Optional tiny-LLM dialogue for NervePet.

The pet's body is still driven only by the FlyWire connectome.  This module
only gives a tiny local GGUF model a random impulse and a short platform to
speak from.  The pet is not asked to interpret a fixed script or reference
line; the model is free to answer in any language or with nonsense.

If no model/server is present, or while the server is loading, the caller
falls back to the hand-written Chinese dialogue bank.  No network access is
required after the model has been downloaded.
"""

from __future__ import annotations

import json
import os
import queue
import random
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

# Fixed bundled character models: LoafLM-10M (default, license: other),
# BeeLLM-Somnia 13M (Apache-2.0), the user-requested
# distilgpt2-finetuned-databricks Q4_K_M (Apache-2.0), and the user-requested
# ONIX-pythia-70m Q8_0 (Apache-2.0).  They are local
# random-text models; the fixed Chinese bank is separate and mixed in for
# occasional Chinese.
_MODEL_CANDIDATES = (
    "/usr/share/nervepet/models/LoafLM-10M-F32.gguf",
    "~/.local/share/nervepet/models/LoafLM-10M-F32.gguf",
    "models/LoafLM-10M-F32.gguf",
    "/usr/share/nervepet/models/BeeLLM-13M-Somnia-Q8_0.gguf",
    "~/.local/share/nervepet/models/BeeLLM-13M-Somnia-Q8_0.gguf",
    "~/.local/share/nervepet/models/BeeLLM-13M-Somnia.gguf",
    "models/BeeLLM-13M-Somnia-Q8_0.gguf",
    "/usr/share/nervepet/models/distilgpt2-finetuned-databricks.Q4_K_M.gguf",
    "~/.local/share/nervepet/models/distilgpt2-finetuned-databricks.Q4_K_M.gguf",
    "models/distilgpt2-finetuned-databricks.Q4_K_M.gguf",
    "/usr/share/nervepet/models/pythia-70m-Q8_0.gguf",
    "~/.local/share/nervepet/models/pythia-70m-Q8_0.gguf",
    "models/pythia-70m-Q8_0.gguf",
)
MODEL_LABELS = {
    "loaf": "LoafLM-10M",
    "bee": "BeeLLM-13M",
    "databricks": "DistilGPT2-82M",
    "distilgpt2": "DistilGPT2-82M",
    "pythia": "Pythia-70M",
}
_MODEL_NEEDLES = {
    "loaf": ("loaf",),
    "bee": ("beellm",),
    "databricks": ("databricks", "distilgpt2"),
    "distilgpt2": ("distilgpt2", "databricks"),
    "pythia": ("pythia",),
}

_SERVER_CANDIDATES = (
    "~/.local/bin/llama-server",
    "~/llama.cpp/build/bin/llama-server",
    "/usr/lib/nervepet/llm/llama-server",
    "/usr/local/bin/llama-server",
    "/usr/bin/llama-server",
)

MAX_REPLY_CHARS = 90
_BAD_REPLY = re.compile(
    r"(我是\s*AI|作为\s*AI|人工智能|语言模型|系统提示|参考台词|提示词|"
    r"AI\s*助手|我是一个\s*AI|说一句|请改写|用第一人称|^事件\s*[:：]|"
    r"^神经读数\s*[:：]|^参考\s*[:：]|我是桌面宠物|as an AI|language model|"
    r"say one short|you are a tiny bee|one short line|come to mind|"
    r"I am an AI|I am an assistant|body note)",
    re.IGNORECASE,
)


@dataclass
class LLMRequest:
    system: str
    user: str
    fallback: str
    kind: str = ""
    seconds: float | None = None
    force: bool = False
    seq: int = 0
    avoid: tuple[str, ...] = ()


@dataclass
class LLMResult:
    text: str
    used_ai: bool
    fallback: str
    kind: str
    seconds: float | None
    force: bool
    seq: int


def _find_model(explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit).expanduser()
        if p.is_dir():
            files = sorted(p.glob("*.gguf"))
            return files[0] if files else None
        return p if p.is_file() else None
    for raw in _MODEL_CANDIDATES:
        p = Path(raw).expanduser()
        if p.is_file():
            return p
    return None


def find_model_named(key: str) -> Path | None:
    """Find one of the fixed bundled character models."""
    needles = _MODEL_NEEDLES.get(key.lower())
    if not needles:
        return None
    for raw in _MODEL_CANDIDATES:
        p = Path(raw).expanduser()
        if p.is_file() and any(n in p.name.lower() for n in needles):
            return p
    return None


def _find_server(explicit: str | None) -> str | None:
    if explicit:
        p = Path(explicit).expanduser()
        return str(p) if p.is_file() else None
    env = (os.environ.get("NERVEPET_LLAMA_SERVER")
           or os.environ.get("NERVEPET_LLM_SERVER"))
    if env:
        p = Path(env).expanduser()
        if p.is_file():
            return str(p)
    for raw in _SERVER_CANDIDATES:
        p = Path(raw).expanduser()
        if p.is_file():
            return str(p)
    import shutil
    return shutil.which("llama-server")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def clean_free_reply(raw: str, avoid: tuple[str, ...] = ()) -> str:
    """Keep one short spoken line, in any language, and reject prompt echoes.

    The speaker is deliberately allowed to be random, English, Chinese or a
    little nonsensical.  We only remove UI-breaking artifacts: think tags,
    BeeLLM's ``[mood:level]`` prefix, role prefixes, repeated complete
    sentences, prompt-echo phrases and runaway length.
    """
    if not raw:
        return ""
    s = re.sub(r"<think>.*?</think>", "", raw, flags=re.S)
    s = s.replace("</think>", "").replace("<think>", "")
    s = s.strip().splitlines()[0].strip() if s.strip() else ""
    s = s.strip(" \t\"'“”‘’「」『』`")
    s = re.sub(r"<\|[^|]+\|>", "", s)
    s = re.sub(r"</?[A-Za-z][^<>]{0,31}>", "", s)
    s = re.sub(r"^\s*\[[a-zA-Z]+:(?:low|high)\]\s*", "", s)
    s = s.strip(" \t\"'“”‘’「」『』`")
    s = re.sub(r"^(bee|assistant|somnia|mellifera|loaf|cat)\s*:\s*", "", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip()
    if not s or _BAD_REPLY.search(s):
        return ""
    if s in avoid:
        return ""
    if len(s) > MAX_REPLY_CHARS:
        sentence = re.match(r"(.+?[.!?。！？])(?:\s|$)", s)
        if sentence:
            s = sentence.group(1).strip()
        else:
            s = s[:MAX_REPLY_CHARS].rsplit(" ", 1)[0].strip()
    if len(s) > MAX_REPLY_CHARS:
        return ""
    if not re.search(r"[A-Za-z\u4e00-\u9fff]", s):
        return ""
    sentences = [x.strip() for x in re.split(r"(?<=[.!?。！？])\s*", s) if x.strip()]
    if len(sentences) >= 2 and len(set(sentences)) < len(sentences):
        return ""
    return s


class LLMClient:
    """One local llama-server subprocess with a single async request slot."""

    def __init__(self, model_path: str | None = None,
                 server_path: str | None = None,
                 prompt_profile: str | None = None,
                 context: int | None = None):
        self.model = _find_model(model_path)
        self._profile = prompt_profile or self._infer_profile()
        default_context = {"loaf": 128, "databricks": 1024}.get(self._profile, 2048)
        self._context = int(context or default_context)
        self._label = ""
        self.server = _find_server(server_path)
        self.port = 0
        self.proc: subprocess.Popen | None = None
        self.ready = False
        self.error = ""
        self._requests: queue.Queue[LLMRequest | None] = queue.Queue(maxsize=1)
        self._results: queue.Queue[LLMResult] = queue.Queue(maxsize=1)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._busy = False
        self._log = None

    @property
    def available(self) -> bool:
        return bool(self.model and self.server)

    @property
    def model_name(self) -> str:
        return self.model.name if self.model else ""

    def _infer_profile(self) -> str:
        name = self.model_name.lower()
        if "loaf" in name:
            return "loaf"
        if "beellm" in name or "bee" in name:
            return "bee"
        if "databricks" in name or "distilgpt2" in name:
            return "databricks"
        if "pythia" in name or "onix" in name:
            return "pythia"
        if any(part in name for part in ("qwen", "llama", "smol", "instruct", "chat")):
            return "chat"
        return "free"

    @property
    def prompt_profile(self) -> str:
        return self._profile

    @property
    def context(self) -> int:
        return self._context

    @property
    def is_bee(self) -> bool:
        return self._profile == "bee" or "bee" in self.model_name.lower()

    @property
    def is_loaf(self) -> bool:
        return self._profile == "loaf" or "loaf" in self.model_name.lower()

    @property
    def is_databricks(self) -> bool:
        return self._profile == "databricks" or "databricks" in self.model_name.lower()

    @property
    def is_pythia(self) -> bool:
        return self._profile == "pythia" or "pythia" in self.model_name.lower()

    @property
    def is_free(self) -> bool:
        return (self._profile in ("bee", "loaf", "databricks", "pythia", "free")
                or self.is_bee or self.is_loaf or self.is_databricks or self.is_pythia)

    @property
    def short_name(self) -> str:
        if self._label:
            return self._label[:32]
        name = self.model_name.lower()
        if "loaf" in name:
            return "LoafLM-10M"
        if "qwen2.5" in name:
            return "Qwen2.5-0.5B"
        if "qwen3" in name:
            return "Qwen3-0.6B"
        if "beellm" in name:
            return "BeeLLM-13M"
        if "databricks" in name or "distilgpt2" in name:
            return "DistilGPT2-82M"
        if "pythia" in name or "onix" in name:
            return "Pythia-70M"
        return self.model_name[:24]

    def start(self) -> bool:
        if not self.available or self._thread is not None:
            return False
        self._thread = threading.Thread(target=self._serve, name="nervepet-llm",
                                        daemon=True)
        self._thread.start()
        return True

    # ------------------------------------------------------------ worker

    def _serve(self) -> None:
        try:
            self._launch_server()
            if not self._wait_ready():
                self.error = self.error or "llama-server did not become ready"
                return
            while not self._stop.is_set():
                try:
                    req = self._requests.get(timeout=0.25)
                except Exception:
                    continue
                if req is None:
                    break
                try:
                    result = self._generate(req)
                except Exception as exc:
                    result = LLMResult(req.fallback, False, req.fallback,
                                       req.kind, req.seconds, req.force, req.seq)
                    self.error = str(exc)
                self._results.put(result)
        finally:
            self.ready = False
            self._shutdown_server()

    def _launch_server(self) -> None:
        assert self.model and self.server
        self.port = _free_port()
        log_dir = Path(os.environ.get("XDG_CACHE_HOME") or
                       (Path.home() / ".cache")) / "nervepet"
        log_dir.mkdir(parents=True, exist_ok=True)
        self._log = open(log_dir / "llm-server.log", "a", encoding="utf-8")
        # Tiny wrapper sets PR_SET_PDEATHSIG before exec'ing llama-server, so
        # the model server cannot outlive a pet that is killed or crashes.
        wrapper = (
            "import ctypes, os, signal, sys\n"
            "libc = ctypes.CDLL(None, use_errno=True)\n"
            "libc.prctl(1, signal.SIGTERM)\n"
            "os.execv(sys.argv[1], sys.argv[1:])\n"
        )
        cmd = [
            sys.executable, "-c", wrapper, self.server, "-m", str(self.model),
            "--host", "127.0.0.1", "--port", str(self.port),
            "-c", str(self._context), "--parallel", "1", "--no-webui",
        ]
        self.proc = subprocess.Popen(
            cmd, stdin=subprocess.DEVNULL, stdout=self._log, stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    def _wait_ready(self) -> bool:
        deadline = time.monotonic() + 90.0
        while time.monotonic() < deadline:
            if self._stop.is_set():
                return False
            if self.proc is not None and self.proc.poll() is not None:
                self.error = "llama-server exited while loading"
                return False
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{self.port}/health", timeout=1.0
                ) as response:
                    data = json.loads(response.read().decode("utf-8", "replace"))
                    if data.get("status") == "ok":
                        self.ready = True
                        return True
            except Exception:
                pass
            time.sleep(0.25)
        self.error = "llama-server timeout"
        return False

    def _shutdown_server(self) -> None:
        proc, self.proc = self.proc, None
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
            try:
                proc.wait(timeout=1.0)
            except Exception:
                pass
        if self._log is not None:
            try:
                self._log.close()
            except Exception:
                pass
            self._log = None

    # ------------------------------------------------------------- request

    def request(self, *, system: str, user: str, fallback: str,
                kind: str = "", seconds: float | None = None,
                force: bool = False, seq: int = 0,
                avoid: tuple[str, ...] = ()) -> bool:
        if not self.ready or self._busy:
            return False
        self._busy = True
        try:
            self._requests.put_nowait(LLMRequest(
                system=system, user=user, fallback=fallback,
                kind=kind, seconds=seconds, force=force, seq=seq,
                avoid=avoid,
            ))
            return True
        except Exception:
            self._busy = False
            return False

    def poll(self) -> LLMResult | None:
        if not self._busy:
            return None
        try:
            result = self._results.get_nowait()
        except Exception:
            return None
        self._busy = False
        return result

    # ------------------------------------------------------------ generate

    def _payload(self, req: LLMRequest) -> dict:
        if self.is_free:
            messages = [{"role": "user", "content": req.user}]
            return {
                "model": "nervepet",
                "messages": messages,
                "max_tokens": 40,
                # Expressive pet speech, not factual assistant output.
                "temperature": 1.08,
                "top_k": 50,
                "top_p": 0.98,
                "min_p": 0.02,
                "repeat_penalty": 1.08,
                "seed": random.randrange(2 ** 31),
                # Keep the utterance but prevent it spilling into a second UI line.
                "stop": ["\n"],
            }
        messages = [
            {"role": "system", "content": req.system},
            {"role": "user", "content": req.user},
        ]
        payload = {
            "model": "nervepet",
            "messages": messages,
            "max_tokens": 60,
            "temperature": 0.9,
            "top_p": 0.95,
            "seed": random.randrange(2 ** 31),
            "stop": ["\n"],
        }
        if "qwen3" in self.model_name.lower():
            payload["chat_template_kwargs"] = {"enable_thinking": False}
        return payload

    def _chat_raw(self, payload: dict) -> str:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/v1/chat/completions",
            data=data, headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=60.0) as response:
            body = json.loads(response.read().decode("utf-8", "replace"))
        return body["choices"][0]["message"]["content"]

    def _generate(self, req: LLMRequest) -> LLMResult:
        # Tiny models are cheap: retry a couple of times when the sampled line
        # is empty, a prompt echo, or one of the lines we just said.
        attempts = 3 if self.is_free else 2
        for _ in range(attempts):
            raw = self._chat_raw(self._payload(req))
            text = clean_free_reply(raw, req.avoid)
            if text:
                return LLMResult(text, True, req.fallback, req.kind,
                                 req.seconds, req.force, req.seq)
        return LLMResult(req.fallback, False, req.fallback, req.kind,
                         req.seconds, req.force, req.seq)

    def close(self) -> None:
        self._stop.set()
        self.ready = False
        try:
            self._requests.put_nowait(None)
        except Exception:
            pass
        thread, self._thread = self._thread, None
        if thread is not None:
            thread.join(timeout=5.0)
        self._shutdown_server()
