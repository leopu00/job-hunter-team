//! The release channel the app was built for (build.rs, from the CI's
//! JHT_CHANNEL & co.; rules in release_channel_rules.rs).
//!
//! Production (the default): install.sh (install.ps1 on Windows) from
//! jobhunterteam.ai, checked against the digest compiled from installer.sha256
//! (installer-windows.sha256), run as it is.
//! Test (only builds made for the end-to-end tester): install.sh or install.ps1
//! of ONE commit from raw.githubusercontent.com, checked against the digest the
//! CI computed from that commit, and run with that commit's coordinates
//! (`--source-sha`, `--image`, `--expected-image-digest`; for install.ps1
//! `-SourceSha`, `-Image`, `-ExpectedImageDigest`): the installer
//! fetches compose and wrapper of the same commit and pins the image, so the
//! later fixed `jht up`, `jht team start`... use it without any variable.
//! The coordinates are public and travel as installer arguments; stdin keeps
//! its own contract (digest, pairing token, installer bytes).

use crate::release_channel_rules::{resolve_with_core, with_extras, TestChannel};
use std::path::Path;

const PRODUCTION_INSTALL_URL: &str = "https://jobhunterteam.ai/install.sh";
#[cfg_attr(not(windows), allow(dead_code))]
const PRODUCTION_INSTALL_PS1_URL: &str = "https://jobhunterteam.ai/install.ps1";
const SOURCE_REPOSITORY: &str = "leopu00/job-hunter-team";

/// Whether install.sh / install.ps1 of the test commits know `--expected-core-digest` / `-ExpectedCoreDigest`.
/// They do not yet (today the core image comes only from the release pin): an argument they do not know would stop
/// them, so the second digest is carried by the build and is NOT passed until the installers take it. The day they
/// do, this is the one line that changes (and `the_core_digest_waits_for_the_installers` below).
const INSTALLERS_TAKE_CORE_DIGEST: bool = false;

/// The channel compiled into this build. build.rs already refused a bad
/// test build; a value that does not pass the rules again is an error here,
/// never a fallback to production.
pub(crate) fn current() -> Result<Option<TestChannel>, &'static str> {
    from_build(
        env!("JHT_BUILD_CHANNEL"),
        env!("JHT_BUILD_SOURCE_SHA"),
        env!("JHT_BUILD_RUNTIME_IMAGE"),
        env!("JHT_BUILD_RUNTIME_IMAGE_DIGEST"),
        env!("JHT_BUILD_INSTALL_SHA256"),
        env!("JHT_BUILD_INSTALL_PS1_SHA256"),
        env!("JHT_BUILD_RUNTIME_CORE_IMAGE_DIGEST"),
        env!("JHT_BUILD_RUNTIME_EXTRAS_IMAGE_DIGEST"),
    )
}

fn from_build(
    channel: &str,
    source_sha: &str,
    runtime_image: &str,
    image_digest: &str,
    install_sha256: &str,
    install_ps1_sha256: &str,
    core_image_digest: &str,
    extras_image_digest: &str,
) -> Result<Option<TestChannel>, &'static str> {
    let resolved = resolve_with_core(
        Some(channel),
        Some(source_sha),
        Some(runtime_image),
        Some(image_digest),
        Some(install_sha256),
        Some(install_ps1_sha256),
        Some(core_image_digest),
    )
    .map_err(|_| "installer_digest_invalid")?;
    with_extras(resolved, Some(extras_image_digest)).map_err(|_| "installer_digest_invalid")
}

pub(crate) fn install_url(channel: Option<&TestChannel>) -> String {
    match channel {
        None => PRODUCTION_INSTALL_URL.to_owned(),
        Some(test) => format!(
            "https://raw.githubusercontent.com/{SOURCE_REPOSITORY}/{}/scripts/install.sh",
            test.source_sha
        ),
    }
}

/// The digest install.sh must have: the compiled production one, or the
/// test commit's.
pub(crate) fn install_digest<'a>(channel: Option<&'a TestChannel>, production: &'a str) -> &'a str {
    channel.map_or(production, |test| test.install_sha256.as_str())
}

/// The installer's extra arguments: none in production.
pub(crate) fn installer_args(channel: Option<&TestChannel>) -> Vec<String> {
    channel.map_or_else(Vec::new, |test| {
        let mut args = vec![
            // For now the installers stop on a Mac and on Windows: a test build is one of our own tests there.
            "--allow-unsupported-platform".to_owned(),
            "--source-sha".to_owned(),
            test.source_sha.clone(),
            "--image".to_owned(),
            test.runtime_image.clone(),
            "--expected-image-digest".to_owned(),
            test.image_digest.clone(),
        ];
        // The two-level runtime: the installer pulls only the core image, checked against its own digest.
        if let (true, Some(core)) = (INSTALLERS_TAKE_CORE_DIGEST, &test.core_image_digest) {
            args.extend(["--expected-core-digest".to_owned(), core.clone()]);
        }
        // The tools on request (live screen, LinkedIn sign-in): the image of the same commit, pinned by digest.
        if let Some(extras) = &test.extras_image_digest {
            args.extend(["--extras-image-digest".to_owned(), extras.clone()]);
        }
        args
    })
}

/// Windows: where install.ps1 comes from.
#[cfg_attr(not(windows), allow(dead_code))]
pub(crate) fn install_ps1_url(channel: Option<&TestChannel>) -> String {
    match channel {
        None => PRODUCTION_INSTALL_PS1_URL.to_owned(),
        Some(test) => format!(
            "https://raw.githubusercontent.com/{SOURCE_REPOSITORY}/{}/scripts/install.ps1",
            test.source_sha
        ),
    }
}

/// Windows: the digest install.ps1 must have, the compiled production one
/// (installer-windows.sha256) or the test commit's.
#[cfg_attr(not(windows), allow(dead_code))]
pub(crate) fn install_ps1_digest<'a>(
    channel: Option<&'a TestChannel>,
    production: &'a str,
) -> &'a str {
    channel.map_or(production, |test| test.install_ps1_sha256.as_str())
}

/// Windows: install.ps1's extra arguments, after `-File <script>`; none in
/// production.
#[cfg_attr(not(windows), allow(dead_code))]
pub(crate) fn install_ps1_args(channel: Option<&TestChannel>) -> Vec<String> {
    channel.map_or_else(Vec::new, |test| {
        let mut args = vec![
            "-AllowUnsupportedPlatform".to_owned(),
            "-SourceSha".to_owned(),
            test.source_sha.clone(),
            "-Image".to_owned(),
            test.runtime_image.clone(),
            "-ExpectedImageDigest".to_owned(),
            test.image_digest.clone(),
        ];
        if let (true, Some(core)) = (INSTALLERS_TAKE_CORE_DIGEST, &test.core_image_digest) {
            args.extend(["-ExpectedCoreDigest".to_owned(), core.clone()]);
        }
        if let Some(extras) = &test.extras_image_digest {
            args.extend(["-ExtrasImageDigest".to_owned(), extras.clone()]);
        }
        args
    })
}

/// The file install.sh and install.ps1 write in the host runtime dir for a
/// test install: the canonical by-digest ref of its image.
pub(crate) const IMAGE_PIN: &str = "runtime-image";

/// Whether an installed runtime may be reused instead of running the
/// installer again. A production build reuses only a production runtime: one
/// with a test install's image pin (file, link or anything there) would run
/// the test commit's image. A test build never reuses: the pin names only the
/// image, and two commits can share it (`:master-arthur`), so an earlier test
/// build's compose and wrapper would stay. The installer is idempotent.
pub(crate) fn installed_runtime_reusable(
    channel: Option<&TestChannel>,
    runtime_dir: &Path,
) -> bool {
    channel.is_none()
        && matches!(
            std::fs::symlink_metadata(runtime_dir.join(IMAGE_PIN)),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound
        )
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::release_channel_rules::{resolve, resolve_with_core};
    use crate::release_channel_rules::{valid_image_digest, valid_runtime_image, valid_source_sha};

    const SHA: &str = "0123456789abcdef0123456789abcdef01234567";
    const DIGEST: &str = "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
    const INSTALL: &str = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
    const CORE: &str = "sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee";
    const EXTRAS: &str = "sha256:ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff";
    const INSTALL_PS1: &str = "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd";

    fn test_channel(image: &str) -> TestChannel {
        resolve(
            Some("test"),
            Some(SHA),
            Some(image),
            Some(DIGEST),
            Some(INSTALL),
            Some(INSTALL_PS1),
        )
        .unwrap()
        .unwrap()
    }

    #[test]
    fn production_is_unchanged_without_any_variable() {
        assert_eq!(resolve(None, None, None, None, None, None), Ok(None));
        assert_eq!(from_build("production", "", "", "", "", "", "", ""), Ok(None));
        assert_eq!(install_url(None), "https://jobhunterteam.ai/install.sh");
        assert_eq!(install_digest(None, "compiled"), "compiled");
        assert!(installer_args(None).is_empty());
        assert_eq!(
            install_ps1_url(None),
            "https://jobhunterteam.ai/install.ps1"
        );
        assert_eq!(install_ps1_digest(None, "compiled"), "compiled");
        assert!(install_ps1_args(None).is_empty());
        // This very build (cargo test, no CI variables) is production.
        assert_eq!(current(), Ok(None));
    }

    #[test]
    fn a_test_build_installs_one_commit_with_its_image() {
        let test = test_channel("ghcr.io/leopu00/jht:master-arthur");
        assert_eq!(
            install_url(Some(&test)),
            format!("https://raw.githubusercontent.com/leopu00/job-hunter-team/{SHA}/scripts/install.sh")
        );
        assert_eq!(install_digest(Some(&test), "compiled"), INSTALL);
        assert_eq!(
            installer_args(Some(&test)),
            [
                "--allow-unsupported-platform",
                "--source-sha",
                SHA,
                "--image",
                "ghcr.io/leopu00/jht:master-arthur",
                "--expected-image-digest",
                DIGEST
            ]
        );
        assert_eq!(
            install_ps1_url(Some(&test)),
            format!("https://raw.githubusercontent.com/leopu00/job-hunter-team/{SHA}/scripts/install.ps1")
        );
        assert_eq!(install_ps1_digest(Some(&test), "compiled"), INSTALL_PS1);
        assert_eq!(
            install_ps1_args(Some(&test)),
            [
                "-AllowUnsupportedPlatform",
                "-SourceSha",
                SHA,
                "-Image",
                "ghcr.io/leopu00/jht:master-arthur",
                "-ExpectedImageDigest",
                DIGEST
            ]
        );
        let pinned = test_channel(&format!("ghcr.io/leopu00/jht@{DIGEST}"));
        assert_eq!(pinned.image_digest, DIGEST);
    }

    #[test]
    fn the_core_digest_waits_for_the_installers() {
        let mut test = test_channel("ghcr.io/leopu00/jht:master-arthur");
        test.core_image_digest = Some(CORE.to_owned());
        assert!(!INSTALLERS_TAKE_CORE_DIGEST);
        assert!(!installer_args(Some(&test)).iter().any(|arg| arg.contains("core")));
        assert!(!install_ps1_args(Some(&test)).iter().any(|arg| arg.contains("Core")));
        // the build carries it, refuses a malformed one and the full image's own digest
        let with = |core| resolve_with_core(Some("test"), Some(SHA), Some("ghcr.io/leopu00/jht:master-arthur"), Some(DIGEST), Some(INSTALL), Some(INSTALL_PS1), core);
        assert_eq!(with(Some(CORE)).unwrap().unwrap().core_image_digest.as_deref(), Some(CORE));
        assert_eq!(with(None).unwrap().unwrap().core_image_digest, None);
        for bad in ["sha256:abc", DIGEST, "eeee"] {
            assert!(with(Some(bad)).is_err(), "{bad}");
        }
        // a core digest without the test channel is no build
        assert!(resolve_with_core(None, None, None, None, None, None, Some(CORE)).is_err());
    }

    #[test]
    fn a_test_build_with_the_extras_digest_passes_it_to_both_installers() {
        let mut test = test_channel("ghcr.io/leopu00/jht:master-arthur");
        test.extras_image_digest = Some(EXTRAS.to_owned());
        let sh = installer_args(Some(&test));
        assert_eq!(sh[sh.len() - 2..], ["--extras-image-digest", EXTRAS]);
        let ps = install_ps1_args(Some(&test));
        assert_eq!(ps[ps.len() - 2..], ["-ExtrasImageDigest", EXTRAS]);
        // well formed, only with the test channel, not the full image's nor the core image's digest
        let resolved = || Some(test_channel("ghcr.io/leopu00/jht:master-arthur"));
        assert_eq!(with_extras(resolved(), Some(EXTRAS)).unwrap().unwrap().extras_image_digest.as_deref(), Some(EXTRAS));
        assert_eq!(with_extras(resolved(), None).unwrap().unwrap().extras_image_digest, None);
        assert_eq!(with_extras(resolved(), Some("  ")).unwrap().unwrap().extras_image_digest, None);
        for bad in ["sha256:abc", DIGEST, "ffff"] {
            assert!(with_extras(resolved(), Some(bad)).is_err(), "{bad}");
        }
        let mut with_core = test_channel("ghcr.io/leopu00/jht:master-arthur");
        with_core.core_image_digest = Some(CORE.to_owned());
        assert!(with_extras(Some(with_core), Some(CORE)).is_err());
        assert!(with_extras(None, Some(EXTRAS)).is_err());
        // without it, the arguments are those of before
        let plain = test_channel("ghcr.io/leopu00/jht:master-arthur");
        assert!(!installer_args(Some(&plain)).iter().any(|arg| arg.contains("extras")));
        assert!(!install_ps1_args(Some(&plain)).iter().any(|arg| arg.contains("Extras")));
    }

    /// build.rs's logic, run: what a build compiles in from the CI's
    /// variables, and the refusal of a half-configured test build.
    #[test]
    fn the_build_script_logic_refuses_a_test_build_with_a_value_missing() {
        use crate::release_channel_rules::{build_env, BUILD_INPUTS};
        let full = [
            ("JHT_CHANNEL", "test"),
            ("JHT_SOURCE_SHA", SHA),
            ("JHT_RUNTIME_IMAGE", "ghcr.io/leopu00/jht:master-arthur"),
            ("JHT_RUNTIME_IMAGE_DIGEST", DIGEST),
            ("JHT_INSTALL_SHA256", INSTALL),
            ("JHT_INSTALL_PS1_SHA256", INSTALL_PS1),
            ("JHT_RUNTIME_CORE_IMAGE_DIGEST", CORE),
            ("JHT_RUNTIME_EXTRAS_IMAGE_DIGEST", EXTRAS),
        ];
        assert_eq!(full.map(|(name, _)| name), BUILD_INPUTS);
        let build = |skip: &str| {
            build_env(|name| {
                full.iter()
                    .find(|(given, _)| *given == name && name != skip)
                    .map(|(_, value)| (*value).to_owned())
            })
        };

        // A full test build: every compiled value is read back by current()
        // and gives the same channel.
        let compiled = build("").unwrap();
        let source = include_str!("release_channel.rs");
        for (name, _) in &compiled {
            assert!(source.contains(&format!("env!(\"{name}\")")), "{name}");
        }
        let [c, s, i, d, sh, ps, core, extras] = compiled.map(|(_, value)| value);
        assert_eq!(c, "test");
        assert_eq!(
            from_build(&c, &s, &i, &d, &sh, &ps, &core, &extras),
            Ok(Some(TestChannel {
                core_image_digest: Some(CORE.to_owned()),
                extras_image_digest: Some(EXTRAS.to_owned()),
                ..test_channel("ghcr.io/leopu00/jht:master-arthur")
            }))
        );

        // Any value missing: no build.
        for name in &BUILD_INPUTS[1..6] {
            assert!(build(name).is_err(), "{name}");
        }
        // The core digest is the one value a test build may leave out: then it is one image, as before.
        assert!(build("JHT_RUNTIME_CORE_IMAGE_DIGEST").is_ok());
        // So may the extras digest: then the tools on request are not offered.
        assert!(build("JHT_RUNTIME_EXTRAS_IMAGE_DIGEST").is_ok());
        // Nothing given: production, with empty values.
        let production = build_env(|_| None).unwrap();
        assert_eq!(
            production[0],
            ("JHT_BUILD_CHANNEL", "production".to_owned())
        );
        assert!(production[1..].iter().all(|(_, value)| value.is_empty()));
        // A value without the test channel: no build either.
        assert!(build_env(|name| (name == "JHT_SOURCE_SHA").then(|| SHA.to_owned())).is_err());
    }

    /// build.rs itself only prints what build_env returns, and stops the
    /// build on its error: it cannot swallow it.
    #[test]
    fn build_rs_stops_the_build_on_the_rules_error() {
        let build = include_str!("../build.rs");
        let body = &build[build.find("fn emit_release_channel").unwrap()..];
        let body = &body[..body.find("\n}\n").unwrap()];
        for line in [
            "for name in release_channel_rules::BUILD_INPUTS {",
            "println!(\"cargo:rerun-if-env-changed={name}\");",
            "let compiled = release_channel_rules::build_env(|name| env::var(name).ok())",
            ".unwrap_or_else(|error| panic!(\"release channel: {error}\"));",
            "println!(\"cargo:rustc-env={name}={value}\");",
        ] {
            assert!(body.contains(line), "{line}");
        }
        for swallowing in [
            "unwrap_or_default",
            "unwrap_or(",
            ".ok()?",
            "if let Ok",
            "match ",
        ] {
            assert!(!body.contains(swallowing), "{swallowing}");
        }
    }

    #[test]
    fn production_reuses_only_a_production_runtime_and_a_test_build_never_reuses() {
        let root = std::env::temp_dir().join(format!(
            "jht-reuse-{}-{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let runtime = root.join("host-runtime");
        std::fs::create_dir_all(&runtime).unwrap();
        let test = test_channel("ghcr.io/leopu00/jht:master-arthur");
        let pin = runtime.join(IMAGE_PIN);

        // No pin: a production runtime. Production reuses it; a test build
        // installs its own commit over it.
        assert!(installed_runtime_reusable(None, &runtime));
        assert!(!installed_runtime_reusable(Some(&test), &runtime));

        // A test install's pin: production must not run the test image, and a
        // test build does not trust it either (same digest, other commit).
        std::fs::write(&pin, format!("ghcr.io/leopu00/jht@{DIGEST}\n")).unwrap();
        assert!(!installed_runtime_reusable(None, &runtime));
        assert!(!installed_runtime_reusable(Some(&test), &runtime));

        // Anything at the pin's name counts as a pin: a directory, or a
        // link to nowhere.
        std::fs::remove_file(&pin).unwrap();
        std::fs::create_dir(&pin).unwrap();
        assert!(!installed_runtime_reusable(None, &runtime));
        std::fs::remove_dir(&pin).unwrap();
        #[cfg(unix)]
        {
            std::os::unix::fs::symlink(root.join("missing"), &pin).unwrap();
            assert!(!installed_runtime_reusable(None, &runtime));
            std::fs::remove_file(&pin).unwrap();
        }
        assert!(installed_runtime_reusable(None, &runtime));
        let _ = std::fs::remove_dir_all(&root);
    }

    #[test]
    fn a_half_configured_or_malformed_build_is_refused() {
        let image = "ghcr.io/leopu00/jht:master-arthur";
        let refused = |channel, sha, image, digest, install| {
            resolve(channel, sha, image, digest, install, Some(INSTALL_PS1)).is_err()
        };
        // install.ps1's digest: required by a test build, refused without one,
        // and only 64 lowercase hex.
        let full = |install_ps1| {
            resolve(
                Some("test"),
                Some(SHA),
                Some(image),
                Some(DIGEST),
                Some(INSTALL),
                install_ps1,
            )
        };
        assert!(full(Some(INSTALL_PS1)).is_ok());
        assert!(full(None).is_err());
        assert!(full(Some("  ")).is_err());
        let upper = INSTALL_PS1.to_uppercase();
        assert!(full(Some(&upper)).is_err());
        assert!(full(Some(&INSTALL_PS1[1..])).is_err());
        assert!(resolve(None, None, None, None, None, Some(INSTALL_PS1)).is_err());
        // Values without the test channel: never a half production.
        assert!(refused(None, Some(SHA), None, None, None));
        assert!(refused(Some("production"), None, None, None, Some(INSTALL)));
        assert!(refused(Some("staging"), None, None, None, None));
        // The test channel with a value missing.
        assert!(refused(
            Some("test"),
            None,
            Some(image),
            Some(DIGEST),
            Some(INSTALL)
        ));
        assert!(refused(
            Some("test"),
            Some(SHA),
            None,
            Some(DIGEST),
            Some(INSTALL)
        ));
        assert!(refused(
            Some("test"),
            Some(SHA),
            Some(image),
            None,
            Some(INSTALL)
        ));
        assert!(refused(
            Some("test"),
            Some(SHA),
            Some(image),
            Some(DIGEST),
            None
        ));
        // A pinned image that disagrees with the expected digest.
        let other = format!("ghcr.io/leopu00/jht@sha256:{}", "c".repeat(64));
        assert!(refused(
            Some("test"),
            Some(SHA),
            Some(&other),
            Some(DIGEST),
            Some(INSTALL)
        ));
        // The runtime check is the same: a bad compiled value is an error.
        assert_eq!(
            from_build("test", "", image, DIGEST, INSTALL, INSTALL_PS1, "", ""),
            Err("installer_digest_invalid")
        );

        for bad in [
            "0123",
            &SHA.to_uppercase(),
            &format!("{SHA}0"),
            "g123456789abcdef0123456789abcdef01234567",
        ] {
            assert!(!valid_source_sha(bad), "{bad}");
        }
        for bad in [
            "docker.io/library/jht:latest",
            "ghcr.io/leopu00/jhtx:tag",
            "ghcr.io/leopu00/jht",
            "ghcr.io/leopu00/jht:",
            "ghcr.io/leopu00/jht:-tag",
            "ghcr.io/leopu00/jht:tag;rm",
            "ghcr.io/leopu00/jht:tag x",
            "ghcr.io/leopu00/jht@sha256:abc",
        ] {
            assert!(!valid_runtime_image(bad), "{bad}");
        }
        assert!(valid_runtime_image(
            "ghcr.io/leopu00/jht:sha-0123456789abcdef"
        ));
        for bad in ["aaaa", &DIGEST[7..], "sha512:aa", &DIGEST.to_uppercase()] {
            assert!(!valid_image_digest(bad), "{bad}");
        }
    }
}
