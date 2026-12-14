"""The address pasted in a real terminal at the end of the ChatGPT sign-in never appears in it: it holds an access code."""
import errno
import os
import select
import shutil
import subprocess
import time
from pathlib import Path

import pytest

if os.name == "nt":
    pytest.skip("a POSIX terminal", allow_module_level=True)
import pty  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")
STATE = "b" * 43
LINK = ("https://auth.openai.com/api/accounts/authorize?client_id=dynamic_agent_client&agent_name_hint=Pi&ext_agent_host_id=urn%3Auuid%3A"
        "00000000-0000-4000-8000-000000000001&response_type=code&redirect_uri=http%3A%2F%2F127.0.0.1%3A1455%2Fauth%2Fcallback"
        "&resource=https%3A%2F%2Fapi.openai.com%2Fv1&scope=openid+profile+email+offline_access+resource.invoke+chatgpt.tokens.use.direct"
        f"&state={STATE}&code_challenge={'a' * 43}&code_challenge_method=S256&nonce={'n' * 43}")
SCRIPT = """
import { loginChatGpt } from '%(module)s';
const { status } = await loginChatGpt({ method: 'paste', session: '', check: async () => ({ result: 'ok' }), load: async () => ({
  oauth: { async login(i) {
    i.notify({ type: 'auth_url', url: '%(link)s' });
    const address = await i.prompt({ type: 'manual_code' });
    if (!address.includes('code=SECRETCODE&client_id=issued')) throw new Error('wrong address');
    return { type: 'oauth', clientId: 'issued', scopes: ['chatgpt.tokens.use.direct'] };
  } }, store: { async modify() {} } }) });
console.log('STATUS=' + status);
process.exit(0);
"""


def sign_in(tmp_path, typed: bytes) -> str:
    script = tmp_path / "sign-in.mjs"
    script.write_text(SCRIPT % {"module": (ROOT / "cli/src/auth/chatgpt-login.js").as_uri(), "link": LINK}, encoding="utf-8")
    (tmp_path / "i18n-prefs.json").write_text('{"locale": "en"}', encoding="utf-8")
    master, slave = pty.openpty()
    process = subprocess.Popen(["node", str(script)], stdin=slave, stdout=slave, stderr=slave, close_fds=True,
                               env={**os.environ, "JHT_HOME": str(tmp_path), "TERM": "xterm"})
    os.close(slave)
    shown, sent, deadline = b"", False, time.monotonic() + 30
    try:
        while time.monotonic() < deadline:
            if not sent and b"(it stays hidden): " in shown:
                os.write(master, typed)
                sent = True
            if select.select([master], [], [], 0.1)[0]:
                try:
                    chunk = os.read(master, 4096)
                except OSError as error:
                    if error.errno == errno.EIO:
                        break
                    raise
                if not chunk:
                    break
                shown += chunk
            elif process.poll() is not None:
                break
        process.wait(timeout=5)
    finally:
        os.close(master)
        if process.poll() is None:
            process.kill()
    return shown.decode(errors="replace")


@pytest.mark.parametrize("cut", [0, 60], ids=["one-line", "broken-in-two-lines"])
def test_the_pasted_address_is_used_and_never_shown(tmp_path, cut):
    address = f"http://127.0.0.1:1455/auth/callback?code=SECRETCODE&client_id=issued&state={STATE}"
    typed = (address[:cut] + "\r" + address[cut:] if cut else address) + "\r"
    shown = sign_in(tmp_path, typed.encode())
    assert "STATUS=0" in shown, shown
    assert "Address received." in shown and "SECRETCODE" not in shown
    kept = [path for path in tmp_path.rglob("*") if path.is_file() and path.name != "sign-in.mjs" and b"SECRETCODE" in path.read_bytes()]
    assert kept == []


def test_ctrl_c_while_the_address_is_awaited_ends_the_sign_in(tmp_path):
    assert "STATUS=130" in sign_in(tmp_path, b"\x03")
