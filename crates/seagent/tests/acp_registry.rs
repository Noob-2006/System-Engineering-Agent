//! `seagent acp` as the ACP registry's validator sees it: a fresh, empty `SEAGENT_HOME`, one
//! `initialize` line (the exact params of the registry's `client.py`), one reply line. The
//! registry rejects an agent whose `authMethods` is empty; it also needs the reply within its
//! timeout and nothing but JSON on stdout. `authenticate` with Agent Auth must say what to run
//! while no model is configured.

use serde_json::{json, Value};
use std::io::{BufRead, BufReader, Write};
use std::path::PathBuf;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

struct Home(PathBuf);

impl Drop for Home {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn home() -> Home {
    let root = std::env::var_os("TMPDIR").map(PathBuf::from).unwrap_or_else(std::env::temp_dir);
    let d = root.join(format!("seagent-acp-registry-{}", std::process::id()));
    std::fs::create_dir_all(&d).unwrap();
    Home(d)
}

#[test]
fn initialize_from_a_fresh_home_offers_agent_and_terminal_auth() {
    let h = home();
    let mut child = Command::new(env!("CARGO_BIN_EXE_seagent"))
        .arg("acp")
        .env("SEAGENT_HOME", &h.0)
        // Like the validator's sandbox: no CLI logins of the real user (~/.claude, ~/.codex…).
        .env("HOME", &h.0)
        .env("USERPROFILE", &h.0)
        .env("XDG_CONFIG_HOME", h.0.join(".config"))
        .env("SEAGENT_OFFLINE", "1")
        .env("TERM", "dumb")
        .env_remove("OPENAI_API_KEY")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("ANTHROPIC_TOKEN")
        .env_remove("CLAUDE_CODE_OAUTH_TOKEN")
        .env_remove("GOOGLE_API_KEY")
        .env_remove("GEMINI_API_KEY")
        .env_remove("XAI_API_KEY")
        .env_remove("OPENROUTER_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .expect("run seagent acp");
    let mut stdin = child.stdin.take().unwrap();
    let mut out = BufReader::new(child.stdout.take().unwrap());
    let mut ask = |req: Value| -> Value {
        writeln!(stdin, "{req}").unwrap();
        stdin.flush().unwrap();
        let mut line = String::new();
        out.read_line(&mut line).unwrap();
        serde_json::from_str(&line).unwrap_or_else(|e| panic!("stdout is not JSON ({e}): {line:?}"))
    };
    let t = Instant::now();
    let init = ask(json!({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": 1,
        "clientInfo": {"name": "ACP Registry Validator", "version": "1.0.0"},
        "clientCapabilities": {"terminal": true, "fs": {"readTextFile": true, "writeTextFile": true}, "_meta": {"terminal_output": true, "terminal-auth": true}},
    }}));
    assert!(t.elapsed() < Duration::from_secs(60), "initialize took {:?}", t.elapsed());
    assert!(init.get("error").is_none(), "{init}");
    let methods = init["result"]["authMethods"].as_array().unwrap_or_else(|| panic!("no authMethods: {init}"));
    let kinds: Vec<(&str, &str)> = methods.iter().map(|m| (m["id"].as_str().unwrap(), m["type"].as_str().unwrap())).collect();
    assert_eq!(kinds, [("seagent-config", "agent"), ("seagent-setup", "terminal")], "{init}");
    assert_eq!(methods[1]["args"], json!(["--setup"]));
    assert_eq!(init["result"]["agentInfo"]["version"], env!("CARGO_PKG_VERSION"));

    // Nothing configured in this home: Agent Auth answers AUTH_REQUIRED and names the fix.
    let auth = ask(json!({"jsonrpc": "2.0", "id": 2, "method": "authenticate", "params": {"methodId": "seagent-config"}}));
    assert_eq!(auth["error"]["code"], -32000, "{auth}");
    assert!(auth["error"]["message"].as_str().unwrap().contains("seagent setup"), "{auth}");
    let unknown = ask(json!({"jsonrpc": "2.0", "id": 3, "method": "authenticate", "params": {"methodId": "nope"}}));
    assert_eq!(unknown["error"]["code"], -32602, "{unknown}");

    drop(stdin);
    let deadline = Instant::now() + Duration::from_secs(20);
    while child.try_wait().unwrap().is_none() {
        if Instant::now() > deadline {
            let _ = child.kill();
            panic!("seagent acp did not exit after stdin closed");
        }
        std::thread::sleep(Duration::from_millis(50));
    }
}
