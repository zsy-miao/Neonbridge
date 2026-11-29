//! What i95 keeps on disk, for the picker's Storage window: each folder in
//! the output folder (a runtime's build and caches, logs, crash reports...)
//! and VIctory's shared shader/pipeline cache, with their sizes. Deleting one
//! is always the person's choice; saves are never offered.

use std::path::{Path, PathBuf};

pub struct Entry {
    pub label: String,
    pub path: PathBuf,
    pub bytes: u64,
}

/// Never listed: game saves and i95's own setup.
const KEEP: &[&str] = &["save"];

/// Bytes under p. Each entry's size comes from the directory listing itself
/// (no stat per file): output folders hold hundreds of thousands of files.
pub fn size(p: &Path) -> u64 {
    let Ok(rd) = std::fs::read_dir(p) else { return std::fs::metadata(p).map(|m| m.len()).unwrap_or(0) };
    rd.flatten()
        .map(|e| match e.file_type() {
            Ok(t) if t.is_dir() => size(&e.path()),
            Ok(t) if t.is_file() => e.metadata().map(|m| m.len()).unwrap_or(0),
            _ => 0,
        })
        .sum()
}

/// The folders, unmeasured (bytes 0): the window measures them one by one.
pub fn entries() -> Vec<Entry> {
    let pack = crate::runtimes::pack_dir();
    let names = crate::runtimes::names();
    let mut v: Vec<Entry> = std::fs::read_dir(&pack)
        .map(|rd| rd.flatten().filter(|e| e.path().is_dir()).collect::<Vec<_>>())
        .unwrap_or_default()
        .into_iter()
        .filter(|e| !KEEP.iter().any(|k| e.file_name().to_string_lossy().eq_ignore_ascii_case(k)))
        .map(|e| {
            let name = e.file_name().to_string_lossy().into_owned();
            let label = if names.iter().any(|n| *n == name) { format!("{} (build and caches)", crate::runtimes::title(&name)) } else { name };
            Entry { bytes: 0, path: e.path(), label }
        })
        .filter(|e: &Entry| e.path.file_name().is_none_or(|n| n != "src"))
        .collect();
    // src: one source tree per runtime and commit; older commits are leftovers.
    for d in std::fs::read_dir(pack.join("src")).map(|rd| rd.flatten().map(|e| e.path()).filter(|p| p.is_dir()).collect::<Vec<_>>()).unwrap_or_default() {
        let dir = d.file_name().unwrap_or_default().to_string_lossy().into_owned();
        let (name, commit) = dir.rsplit_once('-').unwrap_or((&dir, ""));
        let now = std::fs::read_to_string(crate::runtimes::vendor().join(name).join("UPSTREAM")).ok().is_some_and(|u| !commit.is_empty() && u.trim().starts_with(commit));
        let label = format!("{name} source {commit}{}", if now { "" } else { " (old commit, safe to delete)" });
        v.push(Entry { label, path: d, bytes: 0 });
    }
    if let Some(l) = std::env::var_os("LOCALAPPDATA") {
        let vc = PathBuf::from(l).join("victory").join("cache");
        if vc.is_dir() {
            v.push(Entry { label: "VIctory shader/pipeline cache (shared)".into(), bytes: 0, path: vc });
        }
    }
    v.sort_by(|a, b| a.label.to_lowercase().cmp(&b.label.to_lowercase()));
    v
}

pub fn human(b: u64) -> String {
    let g = b as f64 / (1u64 << 30) as f64;
    if g >= 1.0 { format!("{g:.1} GB") } else { format!("{:.0} MB", b as f64 / (1u64 << 20) as f64) }
}

/// Deletes a listed folder; refuses anything outside the output folder and
/// VIctory's cache.
pub fn delete(p: &Path) -> Result<(), String> {
    let pack = crate::runtimes::pack_dir();
    let vc = std::env::var_os("LOCALAPPDATA").map(|l| PathBuf::from(l).join("victory").join("cache"));
    let ok = p.parent() == Some(pack.as_path()) || p.parent() == Some(pack.join("src").as_path()) || vc.as_deref() == Some(p);
    if !ok || KEEP.iter().any(|k| p.file_name().is_some_and(|n| n.to_string_lossy().eq_ignore_ascii_case(k))) {
        return Err(format!("{} is not one of i95's folders", p.display()));
    }
    if holds_saves(p, 4) {
        return Err(format!("{} holds game saves (a saves folder); move them first", p.display()));
    }
    std::fs::remove_dir_all(p).map_err(|e| format!("{}: {e}", p.display()))
}

/// A `saves` folder within `depth` levels (old save homes such as
/// victory\data\<TITLEID>\saves, before i95 moves them to save\).
fn holds_saves(p: &Path, depth: u32) -> bool {
    depth > 0 && std::fs::read_dir(p).map(|rd| rd.flatten().any(|e| e.file_type().is_ok_and(|t| t.is_dir()) && (e.file_name().eq_ignore_ascii_case("saves") || holds_saves(&e.path(), depth - 1)))).unwrap_or(false)
}
