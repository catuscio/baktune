//! Read-only stdio prototype for the built-in Paper Lanterns example.
use serde_json::{Value, json};
use std::{
    env, fs,
    io::{self, BufRead, Read, Write},
    path::Path,
};

const SNAPSHOT: &str =
    "Library/Application Support/BakTune/Paper Lanterns.baktune/decisions/snapshot.json";
const MAX_LINE: u64 = 1024 * 1024;

fn invalid() -> io::Error {
    io::ErrorKind::InvalidData.into()
}

fn read_json(path: &Path, limit: u64) -> io::Result<Value> {
    let mut options = fs::File::options();
    options.read(true);
    #[cfg(target_os = "macos")]
    {
        use std::os::unix::fs::OpenOptionsExt;
        // Darwin sys/fcntl.h. Reject symlinks in every component at open
        // time and avoid waiting on a FIFO in place of a snapshot.
        const O_NOFOLLOW_ANY: i32 = 0x2000_0000;
        const O_NONBLOCK: i32 = 0x0004;
        options.custom_flags(O_NOFOLLOW_ANY | O_NONBLOCK);
    }
    #[cfg(not(target_os = "macos"))]
    if path.ancestors().any(Path::is_symlink) || !path.symlink_metadata()?.is_file() {
        return Err(invalid());
    }
    let file = options.open(path)?;
    let info = file.metadata()?;
    if !info.is_file() || info.len() > limit {
        return Err(invalid());
    }
    let mut data = Vec::new();
    file.take(limit + 1).read_to_end(&mut data)?;
    if data.len() as u64 > limit {
        return Err(invalid());
    }
    Ok(serde_json::from_slice(&data)?)
}

fn status() -> io::Result<Value> {
    let home = fs::canonicalize(env::var_os("HOME").ok_or_else(invalid)?)?;
    let state = match read_json(&home.join(SNAPSHOT), 4 * 1024 * 1024) {
        Err(e) if e.kind() == io::ErrorKind::NotFound => {
            return Ok(json!({"opened":false, "selections_complete":false, "sections":[]}));
        }
        result => result?,
    };
    let saved = state["saved"].as_object().ok_or_else(invalid)?;
    if state["schema"] != 2
        || state["project"] != "drum-tighten:example:paper-v1"
        || state["mode"] != "review"
        || !state["revision"].is_u64()
        || saved.len() != 2
    {
        return Err(invalid());
    }
    let manifest = env::current_exe()?
        .canonicalize()?
        .with_file_name("paper_v1.json");
    let hashes = read_json(&manifest, 64 * 1024)?;
    // The adjacent manifest must describe the same synthetic audio as this build.
    if hashes != serde_json::from_slice::<Value>(include_bytes!("../../scripts/paper_v1.json"))? {
        return Err(invalid());
    }
    let mut sections = Vec::new();
    let mut complete = true;
    for section in [1, 2] {
        let key = section.to_string();
        let row = saved.get(&key).ok_or_else(invalid)?;
        if !row.is_null()
            && (!row["flag"].is_boolean()
                || ["approved", "sha256", "drySha256"]
                    .iter()
                    .any(|&k| !row[k].is_null() && !row[k].is_string())
                || ["invalid", "unknown"]
                    .iter()
                    .any(|&k| !row[k].is_null() && !row[k].is_boolean()))
        {
            return Err(invalid());
        }
        let choice = row["approved"].as_str().unwrap_or_default();
        let pair = &hashes[&key][choice];
        let valid = pair.is_array()
            && row["sha256"] == pair[0]
            && row["drySha256"] == pair[1]
            && row["invalid"] != true
            && row["unknown"] != true;
        let revisit = row["flag"] == true;
        complete &= valid && !revisit;
        sections.push(json!({
            "section": section, "selected": valid.then_some(choice),
            "revisit": revisit, "needs_choice": !valid || revisit
        }));
    }
    Ok(json!({
        "opened": true, "song": "Paper Lanterns", "revision": state["revision"],
        "sections": sections, "selections_complete": complete
    }))
}

fn serve(request: &Value) -> Option<Value> {
    let id = request.get("id")?;
    let params = &request["params"];
    let mut reply = json!({"jsonrpc":"2.0", "id":id});
    match request["method"].as_str()? {
        "initialize" => {
            let supported = ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"];
            let version = params["protocolVersion"]
                .as_str()
                .filter(|v| supported.contains(v))
                .unwrap_or("2025-11-25");
            reply["result"] = json!({
                "protocolVersion":version, "capabilities":{"tools":{}},
                "serverInfo":{"name":"baktune-demo","version":"0.1.0"}
            });
        }
        "ping" => reply["result"] = json!({}),
        "tools/list" => {
            reply["result"] = json!({"tools":[{
                "name":"demo_decisions",
                "description":"Read the two Paper Lanterns example choices and revisit flags.",
                "inputSchema":{"type":"object","properties":{},"additionalProperties":false},
                "annotations":{"readOnlyHint":true,"openWorldHint":false,"destructiveHint":false}
            }]})
        }
        "tools/call" => {
            if params["name"] != "demo_decisions"
                || params
                    .get("arguments")
                    .is_some_and(|args| !args.as_object().is_some_and(|a| a.is_empty()))
            {
                reply["error"] = json!({
                    "code":-32602, "message":"Only demo_decisions with no arguments is supported"
                });
            } else {
                reply["result"] = match status() {
                    Ok(result) => json!({
                        "content":[{"type":"text","text":result.to_string()}],
                        "structuredContent":result
                    }),
                    Err(_) => json!({"isError":true, "content":[{
                        "type":"text","text":"Reopen the BakTune example to check your choices."
                    }]}),
                };
            }
        }
        _ => reply["error"] = json!({"code":-32601,"message":"Unsupported method"}),
    }
    Some(reply)
}

fn main() -> io::Result<()> {
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    let mut line = Vec::new();
    loop {
        line.clear();
        let size = input
            .by_ref()
            .take(MAX_LINE + 1)
            .read_until(b'\n', &mut line)?;
        if size == 0 {
            return Ok(());
        }
        if size as u64 > MAX_LINE && !line.ends_with(b"\n") {
            input.skip_until(b'\n')?;
            continue;
        }
        if let Ok(request) = serde_json::from_slice(&line)
            && let Some(reply) = serve(&request)
        {
            serde_json::to_writer(&mut output, &reply)?;
            output.write_all(b"\n")?;
            output.flush()?;
        }
    }
}
