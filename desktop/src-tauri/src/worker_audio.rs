//! Keep the player's base64 WAVs borrowed until the final Tauri JSON body.
use serde::Deserialize;
use serde_json::Value;
use std::collections::BTreeMap;

#[derive(Deserialize)]
struct Layers<'a> {
    #[serde(borrow)]
    audio: Vec<&'a str>,
    #[serde(flatten)]
    metadata: BTreeMap<String, Value>,
}

fn canonical_base64(layer: &str) -> bool {
    let data = layer.as_bytes();
    if data.is_empty() || !data.len().is_multiple_of(4) {
        return false;
    }
    let body = if let Some(raw) = data.strip_suffix(b"==") {
        if !b"AQgw".contains(raw.last().unwrap()) {
            return false;
        }
        raw
    } else if let Some(raw) = data.strip_suffix(b"=") {
        if !b"AEIMQUYcgkosw048".contains(raw.last().unwrap()) {
            return false;
        }
        raw
    } else {
        data
    };
    valid_alphabet(body)
}

// Eight independent ASCII comparisons per word. The desktop release profile
// optimizes for size, so a byte loop does not reliably auto-vectorize.
fn valid_alphabet(input: &[u8]) -> bool {
    const ONE: u64 = 0x0101010101010101;
    const TOP: u64 = ONE * 128;
    // With high bits cleared, each byte is <=127. Biasing by 128-lo
    // sets its high bit exactly for values >=lo, with no carry to neighbors.
    fn range(word: u64, lo: u8, hi: u8) -> u64 {
        (word + ONE * (128 - lo as u64)) & !(word + ONE * (127 - hi as u64))
    }
    let (blocks, tail) = input.as_chunks::<8>();
    let mut bad = 0u64;
    for block in blocks {
        let word = u64::from_ne_bytes(*block);
        let x = word & !TOP;
        // ASCII case fold. Only '+' and '/' fold to '/' with bit 2 set.
        let ok = range(x | (32 * ONE), b'a', b'z')
            | range(x, b'0', b'9')
            | range(x | (4 * ONE), b'/', b'/');
        bad |= word | !ok;
    }
    bad & TOP == 0
        && tail
            .iter()
            .all(|b| b.is_ascii_alphanumeric() || matches!(*b, b'+' | b'/'))
}

/// Only canonical, unescaped base64 may bypass serde's second string scan.
/// Any other shape goes through the original JSON path, including error replies.
pub(super) fn section(line: &[u8]) -> Option<(u64, String)> {
    let (sequence, layers): (u64, Layers<'_>) = serde_json::from_slice(line).ok()?;
    if !layers.metadata.get("info")?.is_object()
        || layers.audio.is_empty()
        || !layers.audio.iter().all(|s| canonical_base64(s))
    {
        return None;
    }
    // Preserve serde_json::Value's sorted keys, float representation and
    // escaping byte for byte. The suffix always includes at least "info".
    let mut before = layers.metadata;
    let after = before.split_off("audio");
    let mut body = serde_json::to_string(&before).ok()?;
    body.pop(); // Opening a JSON object for the remaining fields.
    body.reserve(line.len().saturating_sub(body.len()));
    if !before.is_empty() {
        body.push(',');
    }
    body.push_str(r#""audio":["#);
    for (index, layer) in layers.audio.iter().enumerate() {
        if index != 0 {
            body.push(',');
        }
        body.push('"');
        body.push_str(layer);
        body.push('"');
    }
    body.push_str("],");
    body.push_str(&serde_json::to_string(&after).ok()?[1..]);
    Some((sequence, body))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn every_byte_in_every_lane_and_tail() {
        for len in [8, 23] {
            for index in 0..len {
                for b in 0..=255u8 {
                    let mut input = vec![b'Z'; len];
                    input[index] = b;
                    assert_eq!(
                        valid_alphabet(&input),
                        b.is_ascii_alphanumeric() || matches!(b, b'+' | b'/')
                    );
                }
            }
        }
    }

    #[test]
    fn only_canonical_wav_layers_use_the_shortcut() {
        for valid in ["Eg==", "AQI=", "+/+/", "ABCDabcd1234"] {
            assert!(canonical_base64(valid));
        }
        for invalid in [
            "", "/w=", "AA=A", "AA==A===", "eHh=", "AB==", "====", "AA?q", "A   ", "AA\nA", "AéB",
        ] {
            assert!(!canonical_base64(invalid), "{invalid}");
        }
        for input in [
            r#"[1,{"info":{},"audio":["AA==","abcd\u0022"]}]"#,
            r#"[1,{"info":{},"audio":["YQ=="],"audio":["Yg=="]}]"#,
            r#"[1,{"info":{},"audio":["abcd","</script>"]}]"#,
            r#"[1,{"info":{},"audio":[null]}]"#,
            r#"[1,{"info":[],"audio":["AAAA"]}]"#,
            r#"[1,{"audio":["AAAA"]}]"#,
            r#"[1,{"info":{},"audio":["AAAA"]},1]"#,
            r#"[1,{"info":{},"audio":["AAAA"]}]{}"#,
            r#"[1,{"info":{},"audio":["AAAA"],"x":1e999}]"#,
            r#"[1,{"info":{},"audio":["AAAA"],"x":"\ud800"}]"#,
            r#"[1.1,{"info":{},"audio":["AAAA"]}]"#,
        ] {
            assert!(section(input.as_bytes()).is_none(), "{input}");
        }
    }
    #[test]
    fn preserves_json_bytes_including_unicode_numbers_and_nested_fields() {
        for line in [
            r#"[12,{"info":{},"audio":["YQ=="]}]"#,
            r#"[12,{"z":1.25,"aa":{"audio":["other"]},"info":{"text":"\ud55c\n\"\t</script>"},"vu":-0.0,"audio":["AAA=","abcd","Zg=="],"id":18446744073709551615}]"#,
        ] {
            let (seq, body) = section(line.as_bytes()).unwrap();
            let original: Value = serde_json::from_str(line).unwrap();
            assert_eq!(seq, 12);
            assert_eq!(body, serde_json::to_string(&original[1]).unwrap());
        }
    }
}
