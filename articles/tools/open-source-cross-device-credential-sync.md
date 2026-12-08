# Open-Source Cross-Device Credential Sync: Single-Source Vaults, Ephemeral Workstations, and Zero-Footprint Offboarding

**Date:** December 8, 2026

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Summary

Engineers who rotate across personal devices, mobile phones, and temporary high-performance workstations face a recurring credential-management dilemma: saving logins inside each machine's default browser or OS keychain silently scatters secrets across hardware you do not permanently own, while manually retyping complex passphrases invites password reuse. You do not need a proprietary cloud password silo or vendor-locked browser sync to maintain a single, authoritative credential store.

By separating the **canonical vault** from **stateless execution workspaces**, pure open-source tooling delivers cross-device portability with deterministic, zero-footprint workstation offboarding. Two architectures satisfy different operational constraints: a **local-first KDBX v4 peer-to-peer mesh** using **KeePassXC** (`GPL-3.0`), **KeePassDX** (`GPL-3.0-or-later`), and **Syncthing** (`MPL-2.0`), and a **self-hosted web vault bridge** using **Vaultwarden** (`AGPL-3.0`) and **`vw_web_builds`** (`GPL-3.0`) for locked-down machines where local sync agents cannot be installed. Combined with primary-origin write discipline, stateless browser profiles (**Mozilla Firefox** `MPL-2.0` or **ungoogled-chromium** `BSD-3-Clause`), and auto-clearing local transfer mechanisms, you keep one canonical source of truth without stranding credentials in local OS keychains.

## Key Points

* **Single Canonical Vault Prevents Split-Brain Drift:** Anchor all credential creation and rotation in one authoritative encrypted store (your primary personal workstation or mobile device) so secondary machines never accumulate divergent shadow entries.
* **Stateless Browser Isolation Eliminates Keychain Leakage:** Configure temporary workstations with non-persisted browser profiles (`signon.rememberSignons = false` in Firefox, `--password-store=basic` and ephemeral `--user-data-dir` in ungoogled-chromium) so secrets never touch the macOS Keychain, GNOME Keyring, or KWallet.
* **Primary-Origin Write Discipline Governs Every Mutation:** Always generate and store new credentials on the canonical device first, or immediately merge forced resets back into the authoritative vault before ending the session.
* **Local-First P2P Sync vs. Self-Hosted Portal:** Choose **KeePassXC + KeePassDX + Syncthing** for zero-server, file-over-app sovereignty across Android, macOS, and Linux, or **Vaultwarden + `vw_web_builds`** behind a private tunnel when temporary hardware forbids local binaries.
* **Hardware-Gated Cryptography & Zero Cloud Clipboards:** Protect the vault with `Argon2id` key derivation (`RFC 9106`), `AES-256` or `ChaCha20-Poly1305` (`RFC 8439`) authenticated encryption, and FIDO2/HMAC-SHA1 hardware tokens or WebAuthn—and replace cross-device cloud clipboards with **KeePassXC-Browser** native messaging, **Auto-Type**, or auto-clearing local clipboards.

---

## 1. The Credential Drift & Keychain Footprint Problem

When you work across three tiers of hardware—an always-carried **Android phone**, a long-term **personal laptop** (Linux or macOS), and one or more **temporary workhorse machines** (loaner laptops, lab desktops, or rotating build stations)—default OS and browser conveniences actively work against credential hygiene:

1. **Silent Multi-Store Drift:** Accepting a browser's *"Save password?"* prompt on a secondary workstation writes a local copy into that machine's browser profile or OS keychain. When you later rotate that password on your phone, the workhorse retains stale credentials while the canonical store drifts out of sync.
2. **Stranded Secrets on Returnable Hardware:** OS keychains and browser profiles persist encrypted-at-rest blobs tied to your local OS login password. Returning a loaner machine without purging every browser profile, keychain database, and clipboard history cache leaves credential material behind.
3. **Cloud Clipboard Exposure:** Cross-device universal clipboards transmit plaintext copied passwords over vendor relays and often trigger clipboard-history daemons on multiple devices simultaneously.

The architectural fix is straightforward: **treat your personal vault as the sole system of record, and treat temporary workstations as stateless terminals.**

---

## 2. Two Pure Open-Source Sync Architectures

Rather than entrusting credentials to a proprietary cloud account, choose between two pure OSI-approved open-source topologies based on whether your temporary workstations permit installing portable tools or restrict you to a web browser.

```mermaid
flowchart LR
    subgraph Canonical["Canonical Origin (Always-Personal Devices)"]
        PHONE["Android Phone<br/>(KeePassDX · GPL-3.0-or-later)"]
        PERSONAL["Personal Laptop<br/>(KeePassXC · GPL-3.0)"]
    end

    subgraph Mesh["Topology A: Local-First P2P Mesh"]
        SYNC["Syncthing (MPL-2.0)<br/>TLS 1.3 P2P + Versioning"]
        KDBX["Encrypted KDBX v4 File<br/>(Argon2id + AES-256 / ChaCha20)"]
        PHONE <--> SYNC
        PERSONAL <--> SYNC
        SYNC --- KDBX
    end

    subgraph Portal["Topology B: Self-Hosted Web Bridge"]
        VW["Vaultwarden (AGPL-3.0)<br/>+ vw_web_builds (GPL-3.0)"]
        TUNNEL["WireGuard / mTLS Reverse Proxy"]
        VW --- TUNNEL
    end

    subgraph Ephemeral["Temporary Workhorse (Zero OS Keychain Footprint)"]
        BROWSER["Ephemeral Firefox (MPL-2.0)<br/>or ungoogled-chromium (BSD-3-Clause)<br/>--password-store=basic"]
        NATIVE["KeePassXC-Browser / Auto-Type<br/>or 10s Auto-Clear Clipboard"]
        BROWSER <--> NATIVE
    end

    KDBX -. "Portable / RAM-disk session<br/>(wiped on offboard)" .-> NATIVE
    TUNNEL -. "Stateless HTTPS tab<br/>(for locked-down hosts)" .-> BROWSER
```

### Topology A: The File-Over-App KDBX v4 Mesh (`KeePassXC` + `KeePassDX` + `Syncthing`)

This architecture embodies the [File Over App](../philosophy/file-over-app-manifesto.md) principle: your entire credential database lives inside a single, portable **KDBX v4** binary file rather than a vendor-controlled cloud database.

* **Personal Desktop (`KeePassXC`, `GPL-2.0-or-later` / `GPL-3.0`):** Acts as the primary desktop vault manager on Linux or macOS. It enforces `Argon2id` (`RFC 9106`) key derivation, supports `AES-256-CBC` or `ChaCha20-Poly1305` (`RFC 8439`) encryption, integrates with **KeePassXC-Browser** (`GPL-3.0`) via local Unix domain sockets, provides OS-level **Auto-Type** keystroke injection, and clears the local clipboard automatically after a configurable timeout (e.g., `10` seconds).
* **Mobile Vault (`KeePassDX`, `GPL-3.0-or-later`):** Runs natively on Android (distributed cleanly via F-Droid or GitHub releases without proprietary telemetry). It reads and writes the exact same KDBX v4 file, integrates with the Android Autofill Framework, and supports biometric quick-unlock backed by the Android Keystore alongside hardware keyfiles or challenge-response tokens.
* **Peer-to-Peer Sync (`Syncthing`, `MPL-2.0`):** Synchronizes the `.kdbx` file directly between your Android phone, personal laptop, and an optional always-on home node over mutually authenticated TLS 1.3 connections. No central cloud server ever holds or sees your encrypted database, and Syncthing's built-in **Staggered File Versioning** preserves point-in-time recovery snapshots.

### Topology B: The Self-Hosted Web Bridge (`Vaultwarden` + `vw_web_builds`)

When a temporary workhorse machine prohibits installing Syncthing or running a local KeePassXC binary (such as a locked-down corporate jump box or lab kiosk), a self-hosted web portal reproduces the "bookmark-and-tab" zero-install ergonomics without proprietary lock-in:

* **Vaultwarden (`AGPL-3.0`):** A lightweight, memory-safe Rust server implementing the Bitwarden client API protocol, packaged with a self-hosted web vault compiled from **`vw_web_builds`** (`GPL-3.0` / `AGPL-3.0` web vault sources).
* **CLI Companion (`rbw`, `MIT`):** On developer workstations where CLI access is preferred over browser extensions, `rbw` acts as an unofficial pure open-source Rust CLI client with an in-memory background session agent similar to `ssh-agent`.
* **Network Hardening:** Never expose a bare Vaultwarden instance directly to the open internet without layered defenses. Place it behind a **WireGuard** (`GPL-2.0`) mesh or a mutual-TLS (`mTLS`) reverse proxy, keep `SIGNUPS_ALLOWED=false`, disable or network-restrict `/admin`, and require WebAuthn or TOTP second-factor authentication on every new browser session.

---

## 3. Non-Functional Requirements (NFR) Trade-Off Matrix

Each pure open-source credential architecture optimizes for a different combination of sovereignty, offline availability, and temporary-machine ergonomics.

| Architecture | OSI License Stack | Infrastructure Dependency | Temporary-Machine Footprint | Conflict Resolution | Cryptography & 2FA Gating | Best Fit |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **KDBX v4 P2P Mesh**<br/>(`KeePassXC` + `KeePassDX` + `Syncthing`) | `GPL-3.0` / `GPL-3.0-or-later` / `MPL-2.0` | **Zero servers required** (optional always-on home peer improves sync convergence) | **Near-zero** when run from encrypted USB or RAM-disk with ephemeral browser profile | Explicit `.sync-conflict-*` files + `KeePassXC` UUID-level `Merge from database...` | `Argon2id` + `AES-256`/`ChaCha20-Poly1305` + keyfile + FIDO2/HMAC-SHA1 hardware token | Engineers prioritizing file sovereignty, offline access, and zero server ops |
| **Self-Hosted Web Bridge**<br/>(`Vaultwarden` + `vw_web_builds` + `rbw`) | `AGPL-3.0` / `GPL-3.0` / `MIT` | **Requires self-hosted server** (VPS or home server + TLS + backups + VPN/mTLS) | **Zero install** on locked-down hosts (ephemeral browser tab + memory-only session) | Server-side revision locking per cipher item | Client-side `PBKDF2`/`Argon2id` + `AES-256-CBC/HMAC` + WebAuthn / TOTP | Users rotating onto strict machines where local binaries cannot run |
| **Git-Backed Encrypted Store**<br/>(`Pass` / `gopass` + `GnuPG` / `age`) | `GPL-2.0-or-later` / `MIT` / `GPL-3.0` / `BSD-3-Clause` | **Git remote** (self-hosted SSH bare repo or Forgejo/Gitea) | **Medium** (requires Git + GPG/age keys or hardware smartcard on host) | Standard Git commit history + per-file isolation (one file per credential) | `OpenPGP` (GnuPG/YubiKey-compatible smartcard) or `age` (`X25519` + `ChaCha20-Poly1305`) | Terminal-first workflows already managing SSH/GPG hardware keys |

---

## 4. Stateless Browsers, Transfer Hygiene & Offboarding

The defining rule of a temporary workhorse is that **no secret may outlive the active session**. Even the strongest vault encryption fails if the browser writes plaintext or keychain-cached passwords to disk, or if an OS clipboard daemon archives every copied token.

```mermaid
sequenceDiagram
    autonumber
    participant User as Engineer
    participant Vault as Canonical Vault<br/>(KeePassXC / KeePassDX / Vaultwarden)
    participant Browser as Stateless Browser<br/>(Firefox / ungoogled-chromium)
    participant Keychain as Local OS Keychain<br/>(macOS Keychain / GNOME Keyring)

    User->>Vault: Unlock with Master Passphrase + Hardware Token / Biometric
    User->>Browser: Launch ephemeral profile (--no-remote / --incognito --password-store=basic)
    Browser-->>User: Render login form
    User->>Vault: Request credential for exact origin (domain match)
    alt Local Workstation (KeePassXC)
        Vault->>Browser: Inject via KeePassXC-Browser Unix socket or Auto-Type
    else Locked-Down / Manual Fallback
        Vault-->>User: Copy password (10s auto-clear timer armed)
        User->>Browser: Paste into password field
    end
    Browser--xKeychain: Save prompt disabled (signon.rememberSignons=false)
    Note over User,Keychain: Zero entries written to local OS Keychain
```

### Enforcing Zero-Footprint Browser Profiles

* **Mozilla Firefox (`MPL-2.0`):** Create a dedicated disposable profile (`firefox -ProfileManager` or `firefox --no-remote -profile /tmp/ephemeral-ff`), enable **Always use Private Browsing mode**, and set `signon.rememberSignons = false` and `signon.autofillForms = false` in `about:config` (or via a `policies.json` file). When you close the session, delete `/tmp/ephemeral-ff`.
* **ungoogled-chromium (`BSD-3-Clause`):** Launch with explicit isolation flags so Chromium never touches the host's OS credential store or persists session storage:
  ```bash
  ungoogled-chromium \
    --incognito \
    --user-data-dir=/tmp/ephemeral-chromium \
    --password-store=basic \
    --no-first-run
  ```
  Passing `--password-store=basic` prevents Chromium from querying or writing to macOS Keychain, GNOME Keyring, or KWallet. On exit, remove `/tmp/ephemeral-chromium`.

### Replacing Cloud Clipboards with Safe Local Transfer

Do not use cross-device cloud clipboards or OS-wide persistent clipboard history managers when handling vault secrets:

1. **Prefer Native Browser Messaging (`KeePassXC-Browser`) or `Auto-Type`:** Native messaging communicates over a local, ephemeral-key-encrypted Unix domain socket directly into the matched origin's DOM fields, and `Auto-Type` types credentials directly into the active window—**bypassing the OS clipboard entirely**.
2. **Enforce Short Clipboard TTLs When Copying Manually:** In KeePassXC (`Settings -> Security -> Clear clipboard after N seconds`), KeePassDX (`Clipboard timeout`), and Vaultwarden's Web Vault, enforce a `10`–`15` second auto-clear timer and disable OS clipboard-history persistence on workhorse laptops.

### Deterministic Offboarding Checklist

Before returning or wiping a temporary workhorse machine, execute these four steps:

1. **Lock and Unmount the Vault:** Close KeePassXC, unmount any encrypted USB or RAM-disk holding a temporary `.kdbx` copy, and securely delete temporary files (on SSDs/APFS/NVMe, rely on FileVault/LUKS full-disk encryption plus profile deletion rather than assuming single-file `shred` erases wear-leveled blocks).
2. **Revoke Sync & Browser Pairing:** In Syncthing on your personal device, remove the workhorse's Device ID so it can never pull future `.kdbx` updates. Delete the `KeePassXC-Browser` database key entry if a socket pairing was created.
3. **Purge Ephemeral Browser State:** Log out of the Vaultwarden web tab (if used) and delete the `/tmp/ephemeral-*` browser profile directory.
4. **Verify Zero OS Keychain Drift:** Confirm that the local OS Keychain / GNOME Keyring holds zero newly added application or website password items from your tenure on the machine.

---

## 5. Primary-Origin Write Discipline & Conflict-Free Sync

Reading credentials across devices is trivial; **mutating credentials safely** across asynchronous devices is where naive sync setups fail. Follow two strict write rules:

| Operation | Canonical Rule | Recovery If Forced on Secondary Host |
| :--- | :--- | :--- |
| **Creating a New Account** | Generate the password and save the entry **on your personal device first** (`KeePassDX` on Android or `KeePassXC` on your personal laptop), then authenticate on the workhorse. | If created in an ephemeral workhorse session, write the entry into your synced vault *before* closing the tab, and verify sync convergence on your phone. |
| **Rotating / Resetting a Password** | Initiate the reset from the canonical device whenever possible so password generation, history retention, and timestamp update atomically in one `.kdbx` write. | Never rely on memory. Immediately update the existing entry (preserving password history in KDBX v4) and confirm Syncthing completes replication before locking the workhorse. |

### Handling Concurrent Edits Without Data Loss

If both your Android phone and personal laptop modify the `.kdbx` file while offline, **Syncthing** intentionally refuses to silently overwrite either copy. Instead, it creates a timestamped sibling file named `<vault>.sync-conflict-<YYYYMMDD>-<HHMMSS>-<device>.kdbx`.

Never delete a `.sync-conflict-*` file blindly. Instead, open the primary database in **KeePassXC**, choose **`Database -> Merge from database...`**, and select the conflict file. Because KDBX v4 assigns a persistent **UUID** and modification timestamp to every entry and preserves entry history arrays, KeePassXC reconciles additions, rotations, and deletions at the entry level without losing either device's changes. Once merged and verified, delete the `.sync-conflict-*` file so Syncthing converges cleanly.

---

## 6. Failure Modes & Mitigations

| Failure Mode | Symptom / Impact | Root Cause | Pure Open-Source Mitigation |
| :--- | :--- | :--- | :--- |
| **Silent Split-Brain / Lost Password Reset** | A newly rotated password works on one device and fails everywhere else | Concurrent offline edits or ignoring a Syncthing `.sync-conflict` file | Enforce primary-origin writes; enable Syncthing Staggered Versioning; reconcile conflicts strictly via KeePassXC's `Merge from database...` |
| **OS Keychain or Clipboard History Leak** | Returned loaner laptop still retains cached secrets or clipboard entries | Default browser prompt accepted or OS clipboard history daemon active | Enforce `signon.rememberSignons = false` / `--password-store=basic`; prefer `KeePassXC-Browser` or `Auto-Type`; enforce 10s clipboard clear |
| **Single-Copy Vault Loss** | Losing or breaking the primary phone/laptop destroys the entire vault | Confusing "single source of truth" with "single physical copy" | Maintain Syncthing replication to at least two personal nodes plus periodic offline encrypted backups (`LUKS` / `age`) and a physical emergency recovery sheet |
| **Mobile KDF Lockout / Hardware Key Loss** | `KeePassDX` crashes with OOM unlocking the database, or losing a USB token locks out the vault | `Argon2id` memory set above mobile app heap limits, or single-token HMAC-SHA1 binding | Benchmark `Argon2id` memory (`64`–`128 MiB`) on your slowest mobile device; always program an identical backup HMAC-SHA1 hardware token stored offline |
| **Exposed Self-Hosted Vault Portal** | Automated credential stuffing or admin endpoint probing against `Vaultwarden` | Exposing `/admin` or public signups directly on `0.0.0.0:443` | Set `SIGNUPS_ALLOWED=false`, restrict `/admin` and web UI behind WireGuard or mTLS, enforce WebAuthn/TOTP 2FA, and monitor proxy logs |

---

## 7. Socio-Technical Caveats & Threat Boundaries

Technical hygiene fails when human friction exceeds user patience or when architectural boundaries are misunderstood:

* **Be Honest About Active-Host Compromise:** Zero-footprint browser profiles and keychain avoidance protect against **post-offboarding residual exposure**—meaning whoever receives the laptop *after* you return it cannot extract saved credentials from disk. They do **not** protect against a malicious administrator, kernel keylogger, or rogue endpoint agent actively monitoring memory and keystrokes *while* you are logged into that machine. Never unlock your master vault or store an unencrypted keyfile on untrusted or hostile hardware; for high-risk accounts on untrusted machines, prefer hardware-bound FIDO2 passkeys or single-use credentials typed directly from your phone without ever opening the full vault on the host.
* **Ergonomics Drive Compliance:** If retrieving a password on a temporary machine requires six manual steps, engineers eventually revert to pasting secrets into plaintext scratchpads. If your workflow relies heavily on locked-down temporary laptops, adopt **Vaultwarden + `vw_web_builds`** behind WireGuard rather than fighting blocked Syncthing binaries—a slightly simpler pure-OSS workflow you follow 100% of the time beats an idealized setup you bypass under deadline pressure.
* **Personal Portability vs. Team Secret Sharing:** Both the KDBX P2P mesh and personal Vaultwarden setups assume single-owner trust boundaries. Do not share personal `.kdbx` files across teams over Syncthing; organizational secrets require role-scoped access control, short-lived [ephemeral identity primitives](../cloud-native/sandbox-ephemeral-identity-primitive.md), and auditable secret rotation.

---

## Related Articles

- [File Over App: A Manifesto for Digital Longevity](../philosophy/file-over-app-manifesto.md) — why storing durable data in open, portable files rather than proprietary cloud silos protects long-term ownership.
- [Local-First & Zero-Backend Utility Design: Architecting Browser-Native Tools](../design/local-first-zero-backend-utility-design.md) — architectural principles for local-first state ownership, zero telemetry, and explicit browser eviction boundaries.
- [Sandbox and Ephemeral Identity Primitives](../cloud-native/sandbox-ephemeral-identity-primitive.md) — pairing isolated execution boundaries with short-lived, zero-footprint credentials.
- [From Source to Sandbox: Decoupling the Modern Open-Source Code Editor](decoupling-modern-code-editor.md) — separating stateless workstation interfaces from persistent state and execution backends.

## References

- [KeePassXC Documentation & KDBX 4 Specification (GPL-2.0-or-later / GPL-3.0)](https://keepassxc.org/docs/)
- [KeePassXC-Browser Extension (GPL-3.0)](https://github.com/keepassxreboot/keepassxc-browser)
- [KeePassDX — Open-Source Android KDBX Vault (GPL-3.0-or-later)](https://github.com/Kunzisoft/KeePassDX)
- [Syncthing — Continuous Peer-to-Peer File Synchronization & Conflict Handling Docs (MPL-2.0)](https://docs.syncthing.net/)
- [Vaultwarden — Unofficial Bitwarden-Compatible Rust Server (AGPL-3.0)](https://github.com/dani-garcia/vaultwarden)
- [Vaultwarden Web Vault Builds (`vw_web_builds`, GPL-3.0 / AGPL-3.0)](https://github.com/dani-garcia/bw_web_builds)
- [rbw — Unofficial Bitwarden CLI with Memory Agent (MIT)](https://github.com/doy/rbw)
- [Pass — The Standard Unix Password Manager (GPL-2.0-or-later)](https://www.passwordstore.org/)
- [gopass — Slightly More Awesome Standard Unix Password Manager (MIT)](https://www.gopass.pw/)
- [Mozilla Firefox Profile & Enterprise Policy Templates (MPL-2.0)](https://mozilla.github.io/policy-templates/)
- [ungoogled-chromium — Privacy-Hardened Chromium Build (BSD-3-Clause)](https://github.com/ungoogled-software/ungoogled-chromium)
- [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing](https://datatracker.ietf.org/doc/html/rfc9106)
- [RFC 8439 — ChaCha20 and Poly1305 for IETF Protocols](https://datatracker.ietf.org/doc/html/rfc8439)

## Changelog

- **Dec 8, 2026:** Initial publication (conceptually supersedes archived [The GPM Anchor: Using Google Password Manager as a Cross-Device Sync Bridge](../../archive/tools/google-password-manager-sync-strategy.md)).
