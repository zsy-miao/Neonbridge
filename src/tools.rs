//! Build tools a runtime needs (Rust, Visual Studio Build Tools' x64 C++, .NET
//! SDK, Python), installed with winget after the person's yes in the picker.
//! The picker's Install... button gets a `neonbridge:winget:<id>` page for each;
//! without winget, the tool's own download page opens instead.

use std::path::{Path, PathBuf};

pub const RUST: &str = "neonbridge:winget:Rustlang.Rustup";
pub const MSVC: &str = "neonbridge:winget:Microsoft.VisualStudio.2022.BuildTools";
pub const PYTHON: &str = "neonbridge:winget:Python.Python.3.12";
pub const DOTNET8: &str = "neonbridge:winget:Microsoft.DotNet.SDK.8";
pub const DOTNET9: &str = "neonbridge:winget:Microsoft.DotNet.SDK.9";
pub const DOTNET10: &str = "neonbridge:winget:Microsoft.DotNet.SDK.10";

/// The winget id behind a picker page, if it is one.
pub fn winget_id(page: &str) -> Option<&str> {
    page.strip_prefix("neonbridge:winget:")
}

/// The tool's name for a person and its download page (the fallback).
pub fn describe(id: &str) -> (&'static str, &'static str) {
    match id {
        "Rustlang.Rustup" => ("Rust (rustup)", "https://rustup.rs/"),
        "Microsoft.VisualStudio.2022.BuildTools" => ("Visual Studio Build Tools with the x64 C++ tools (several GB)", "https://visualstudio.microsoft.com/visual-cpp-build-tools/"),
        "Python.Python.3.12" => ("Python 3.12", "https://www.python.org/downloads/windows/"),
        "Microsoft.DotNet.SDK.8" => (".NET SDK 8", "https://dotnet.microsoft.com/download/dotnet/8.0"),
        "Microsoft.DotNet.SDK.9" => (".NET SDK 9", "https://dotnet.microsoft.com/download/dotnet/9.0"),
        _ => (".NET SDK 10", "https://dotnet.microsoft.com/download/dotnet/10.0"),
    }
}

pub fn has_winget() -> bool {
    crate::runtimes::command("winget").arg("--version").output().is_ok_and(|o| o.status.success())
}

static MSVC_FOUND: std::sync::Mutex<Option<bool>> = std::sync::Mutex::new(None);

/// Visual Studio (or its Build Tools) with the x64 C++ tools, as vswhere sees
/// it. Asked once (the picker checks every row); `install` asks again.
pub fn has_msvc() -> bool {
    let mut g = MSVC_FOUND.lock().unwrap_or_else(|e| e.into_inner());
    *g.get_or_insert_with(ask_vswhere)
}

fn ask_vswhere() -> bool {
    let pf86 = std::env::var("ProgramFiles(x86)").unwrap_or_else(|_| r"C:\Program Files (x86)".into());
    let vswhere = Path::new(&pf86).join(r"Microsoft Visual Studio\Installer\vswhere.exe");
    crate::runtimes::command(&vswhere)
        .args(["-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"])
        .output()
        .is_ok_and(|o| !String::from_utf8_lossy(&o.stdout).trim().is_empty())
}

/// Installs one winget package; Build Tools with the C++ workload. Windows
/// asks the person to allow each installer.
pub fn install(id: &str) -> Result<(), String> {
    let mut c = crate::runtimes::command("winget");
    c.args(["install", "--exact", "--id", id, "--source", "winget", "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"]);
    if id == "Microsoft.VisualStudio.2022.BuildTools" {
        c.args(["--override", "--wait --passive --norestart --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"]);
    }
    let o = c.output().map_err(|e| format!("winget: {e}"))?;
    // 0x8A15002B: already installed, nothing newer.
    *MSVC_FOUND.lock().unwrap_or_else(|e| e.into_inner()) = None;
    if o.status.success() || o.status.code() == Some(0x8A15002Bu32 as i32) {
        if id == "Rustlang.Rustup" {
            add_to_path(home_cargo_bin());
            let _ = crate::runtimes::command("rustup").args(["default", "stable-x86_64-pc-windows-msvc"]).output();
        }
        return Ok(());
    }
    let out = String::from_utf8_lossy(&o.stdout);
    let last = out.lines().rev().find(|l| !l.trim().is_empty()).unwrap_or("").trim();
    Err(format!("winget install {id} failed ({}): {last}", o.status))
}

fn home_cargo_bin() -> PathBuf {
    std::env::var_os("CARGO_HOME").map(PathBuf::from)
        .or_else(|| std::env::var_os("USERPROFILE").map(|u| PathBuf::from(u).join(".cargo")))
        .unwrap_or_default()
        .join("bin")
}

/// A fresh install's folder for this process (its PATH was read at start).
fn add_to_path(dir: PathBuf) {
    let mut dirs: Vec<PathBuf> = std::env::split_paths(&std::env::var_os("PATH").unwrap_or_default()).collect();
    if !dirs.contains(&dir) {
        dirs.push(dir);
        if let Ok(j) = std::env::join_paths(dirs) {
            // SAFETY: a single env write; readers take a fresh copy per spawn.
            unsafe { std::env::set_var("PATH", j) };
        }
    }
}
