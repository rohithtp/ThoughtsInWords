# Open-Source Ephemeral Compute Sandboxes: MicroVMs, Isolation Boundaries, and Control Planes

**Date:** December 3, 2026
**Last Updated:** December 3, 2026
**Review:** [Expert & Architecture Review Report](../../reviews/cloud-native/open-source-ephemeral-compute-sandboxes-review.md)

> **Scope & Licensing Note:** This article strictly covers pure open-source systems. Premium, proprietary/vendor-locked, and community-edition (open-core) systems are currently not included.

## Summary

Executing untrusted, AI-generated, or user-submitted code safely requires an **ephemeral compute primitive**: an isolated execution environment that boots in milliseconds, runs arbitrary code or multi-step builds without exposing host files, credentials, or internal networks, and destroys itself cleanly upon completion. Standard Linux containers share the host kernel and leave too wide an attack surface for adversarial multi-tenant workloads, whereas traditional full virtual machines boot too slowly and consume too much memory for bursty programmatic tasks. Achieving both millisecond responsiveness and hardware-grade isolation requires matching the runtime boundary to the threat model while keeping untrusted compute strictly separated from user-facing application hosting. This guide maps the pure open-source isolation spectrum—from `runc`, `gVisor`, and `Wasmtime` to `Firecracker`, `Cloud Hypervisor`, `Kata Containers`, and `Microsandbox`—and details how to assemble programmable control planes, Copy-on-Write snapshots, rootless nested containers, and ephemeral workload identities in production.

## Key Points

* **Match the Isolation Boundary to the Threat Model:** Shared-kernel OCI containers (`runc`/`crun`) isolate trusted services, not adversarial code; untrusted execution requires either a user-space syscall kernel (`gVisor`), capability-based WebAssembly (`Wasmtime`), or hardware-virtualized KVM microVMs (`Firecracker`, `Cloud Hypervisor`, `Kata Containers`, `Microsandbox`).
* **Optimize Lifecycle Latency Without Sacrificing Hygiene:** Combine pre-warmed sandbox pools, copy-on-write memory snapshots, and writable root-filesystem overlays to move from multi-second cold starts to tens of milliseconds—while enforcing post-clone cryptographic entropy reseeding and clock synchronization so cloned environments never share randomness or stale timestamps.
* **Run Nested OCI Builds Safely Inside Guest Kernels:** Avoid mounting host container daemon sockets or granting privileged host capabilities; execute rootless `Podman`, `Buildah`, or nested `containerd`/`runc` inside a hardware-isolated microVM guest kernel without requiring nested KVM virtualization.
* **Separate Compute Sandboxes from Hosting & Inject Ephemeral Identity:** Never run untrusted code execution in the same trust domain or egress plane as user-facing web hosting or GitOps preview environments (`Argo CD`/`Flux` + `Envoy Gateway`); enforce default-deny egress through a credential-brokering proxy and issue short-lived `SPIFFE/SPIRE` or OIDC credentials scoped strictly to the session.
* **Adopt Progressively and Respect Operational Complexity:** A custom bare-metal `Firecracker` fleet carries real guest-kernel patching, storage, and on-call burden; encapsulate your sandbox API behind a stable internal contract and start with embeddable `Microsandbox`, `Wasmtime`, or Kubernetes `RuntimeClass` sandboxes before operating custom VMM infrastructure.

---

## Why Untrusted Code Breaks Standard Infrastructure

Modern software platforms increasingly execute code they did not author and cannot trust across three dominant workload archetypes: **autonomous AI coding agents** that write, execute, and debug scripts in tight iterative loops; **interactive playgrounds and live UI builders** that compile user-submitted code on demand; and **untrusted CI/CD runners** that evaluate third-party pull requests and unverified package post-install hooks. Running any of these workloads on shared application hosts risks immediate exfiltration of environment variables, local files, cloud metadata tokens, production databases, and east-west service endpoints.

Addressing this risk demands treating isolated, short-lived execution as a first-class architectural primitive—distinct from long-lived application servers and distinct from user-facing preview deployments. Fortunately, the pure open-source ecosystem now provides every building block needed to assemble self-hosted, vendor-agnostic ephemeral compute platforms with hardware-grade isolation and millisecond responsiveness.

---

## 1. The Ephemeral Compute Primitive & Threat Model

At its core, a **compute sandbox** enforces a strict boundary between untrusted guest execution and trusted host infrastructure. In an ephemeral compute workflow, each session follows a minimal, deterministic lifecycle: **provision → execute → capture output (or snapshot) → destroy**. Nothing is assumed to survive teardown, and every execution starts from an immutable, cryptographically verified base image or snapshot.

### What Must Be Protected

When untrusted code executes inside a sandbox, defense-in-depth must hold across five distinct threat surfaces:

1. **Host Kernel & Memory Boundary:** Guest processes must not exploit Linux syscall vulnerabilities, `io_uring` (Linux's asynchronous I/O ring-buffer syscall interface) bugs, or kernel privilege escalations to break out onto the host OS or read neighboring tenants' memory.
2. **Host Filesystem & Secrets:** Host environment variables, `/proc` host views, kubelet tokens, SSH keys, and mounted secrets must never enter the sandbox namespace or guest address space.
3. **Internal Network & Metadata Endpoints:** Guest code must be blocked by default from reaching RFC 1918 private networks, cluster DNS/API servers, link-local metadata endpoints (`169.254.169.254` and IPv6 equivalents), and east-west production databases (see [Data Isolation Strategies: Designing Multi-Tenant and Multi-Stage Boundaries](data-isolation-multi-tenant-multi-stage.md)).
4. **Compute, Disk & I/O Quotas (Noisy Neighbors):** Fork bombs, infinite loops, memory allocation spikes, and sparse-file disk fills must be hard-capped per sandbox so one runaway session cannot starve concurrent sandboxes on the same node.
5. **Cross-Session Contamination:** Residual temporary files, cached credentials, `/tmp` artifacts, or modified binaries from Session A must never persist into Session B unless explicitly snapshotted and restored under the same tenant boundary.

### Clarifying the Direction of Trust

Standard ephemeral compute sandboxes address a specific threat direction: **protecting a trusted host and co-located tenants from untrusted guest code**. Two adjacent isolation domains solve different problems and should not be conflated:

* **Soft Control-Plane Multi-Tenancy:** Tools like virtual Kubernetes clusters (see [Kubernetes vClusters: Evolution and Key Changes (2024–2026)](../devops/vclusters-evolution-and-changes.md)) isolate API servers and RBAC planes per tenant, but pods scheduled onto shared worker nodes still share a host kernel unless paired with a hardened `RuntimeClass`.
* **Inverse Threat Model (Confidential Computing):** **Confidential Containers (`CoCo`, `Apache-2.0`)** builds on Kata Containers with hardware memory encryption (**AMD SEV-SNP** / **Intel TDX**) to protect *trusted guest workloads* from an *untrusted host or cloud operator*. Standard KVM microVMs protect the host from untrusted guests; CoCo protects guests from the host.

---

## 2. The Open-Source Sandbox Isolation Spectrum

No single isolation mechanism dominates every latency, compatibility, and security requirement. Choosing the right runtime means understanding exactly where the trust boundary sits—specifically, **how much shared host code untrusted guest instructions can invoke directly**.

```mermaid
flowchart LR
    subgraph SharedKernel["Shared Host Kernel (Fastest, Narrowest Boundary)"]
        WRAP["Local Process Wrappers<br/>(Bubblewrap / nsjail / Landlock)"]
        OCI["Standard OCI Container<br/>(runc / crun + seccomp / cgroups v2)"]
    end
    subgraph UserKernel["User-Space Kernel / Capability Boundary"]
        WASM["WebAssembly Runtime<br/>(Wasmtime + WASI 0.2 / 0.3)"]
        GVISOR["Application Kernel<br/>(gVisor runsc Sentry + systrap)"]
    end
    subgraph HardwareVM["Hardware-Virtualized Guest Kernel (KVM / VT-x / AMD-V)"]
        MICRO["KVM MicroVMs<br/>(Firecracker / Cloud Hypervisor /<br/>Kata Containers / Microsandbox)"]
        COCO["Confidential VMs<br/>(Confidential Containers + SEV-SNP / TDX)"]
        FULLVM["Full Virtual Machine<br/>(QEMU + KVM Full Emulation)"]
    end

    SharedKernel -->|"Stronger isolation,<br/>smaller host attack surface"| UserKernel
    UserKernel -->|"Dedicated guest Linux kernel,<br/>hardware memory isolation"| HardwareVM
```

### 1. Shared-Kernel Containers & Local Wrappers (`runc` / `crun`, `Bubblewrap`, `nsjail`)

* **Mechanism:** Standard OCI runtimes—**`runc`** (`Apache-2.0`) and **`crun`** (`GPL-2.0-or-later` CLI / `LGPL-2.1-or-later` `libcrun`)—rely on Linux **namespaces** (PID, mount, network, IPC, UTS, user), **cgroups v2** for resource limits, and **seccomp-BPF** plus **LSMs** (Linux Security Modules, kernel-level mandatory access control frameworks such as `AppArmor`, `SELinux`, and **`Landlock`**) to restrict syscalls and filesystem access. For lightweight, single-user local sandboxing without an OCI daemon, unprivileged process wrappers like **`Bubblewrap`** (`LGPL-2.0-or-later`) and **`nsjail`** (`Apache-2.0`) assemble disposable user/mount namespaces and seccomp filters around individual binaries.
* **Trade-Off:** Startup takes milliseconds with negligible memory overhead, making them ideal for trusted first-party microservices or local developer guardrails (e.g., constraining a local CLI agent's writable directories). However, **every process still shares the single host Linux kernel**. A single zero-day kernel vulnerability or overly permissive capability (`CAP_SYS_ADMIN`) exposes the host and co-located tenants. For adversarial multi-tenant code, treat shared-kernel containers as a packaging format rather than a complete security boundary.

### 2. WebAssembly Capability Sandboxes (`Wasmtime` + WASI 0.2 / 0.3)

* **Mechanism:** **Wasmtime** (`Apache-2.0 WITH LLVM-exception`, Bytecode Alliance) compiles WebAssembly bytecode to native machine code via Cranelift and isolates each guest inside a bounds-checked linear memory space protected by hardware guard pages. Paired with **WASI 0.2 (Preview 2)**, **WASI 0.3.0** (released June 2026), and the **WebAssembly Component Model**, Wasmtime enforces **capability-based security**: a newly instantiated sandbox starts with *zero* ambient authority—no filesystem, no sockets, no environment variables, and no clock—unless the host explicitly passes typed handles (`wasi:filesystem`, `wasi:http`, `wasi:cli`). **WASI 0.3.0** introduces native Component Model asynchronous I/O primitives (`async func`, `stream<T>`, and `future<T>`), eliminating legacy `wasi:io` manual polling boilerplate for network- and tool-calling agent sandboxes. Host embedders deterministically bound CPU consumption via **fuel** (instruction counting) or **epoch interruption**.
* **Trade-Off:** Cold startup takes microseconds to single-digit milliseconds (AOT-compiled) with KiB-to-low-MiB memory overhead and zero KVM dependency. However, Wasmtime cannot execute arbitrary unmodified Linux ELF binaries, native C/Python C-API extensions, or interactive POSIX shells out of the box—it excels at deterministic plugins, policy filters, and Wasm-compiled language runtimes.

### 3. User-Space Application Kernels (`gVisor`)

* **Mechanism:** **gVisor** (`Apache-2.0`) intercepts Linux syscalls issued by a container via its OCI runtime (`runsc`) using its modern default **`systrap`** interception platform (which replaces legacy `ptrace` for substantially lower syscall-trapping overhead) and implements those syscalls inside a memory-safe, Go-written user-space kernel called the **Sentry**. File I/O uses default-enabled **`directfs`**, where the sandboxed **Gofer** process donates host file descriptors to the Sentry so routine container reads and writes bypass per-operation LISAFS RPC round trips while keeping path traversal confined. The host kernel sees only a tiny, heavily seccomp-filtered set of syscalls from the Sentry. Crucially, gVisor does **not** require `/dev/kvm`, enabling strong isolation inside standard public cloud virtual machines where nested virtualization is unavailable.
* **Trade-Off:** Even with `systrap` and `directfs`, syscall-intensive workloads (compiling massive C++ trees, metadata-heavy package installs, or intensive database writes) still pay measurable user-space interception latency compared to native Linux, and niche kernel features or kernel modules remain unsupported.

### 4. Hardware-Virtualized MicroVMs (`Firecracker`, `Cloud Hypervisor`, `Kata Containers`, `Microsandbox`)

MicroVMs combine **hardware-enforced VM isolation** (Intel VT-x, AMD-V, or ARMv8 EL2 via Linux **KVM**) with the **speed and minimalism of containers**. Each sandbox boots its own dedicated Linux guest kernel inside a stripped-down, memory-safe Rust Virtual Machine Monitor (VMM) that drops legacy BIOS, USB, and graphics emulation in favor of a minimal `virtio` device surface:

* **Firecracker** (`Apache-2.0`): Purpose-built Rust VMM (documented in the USENIX NSDI '20 Firecracker paper by Agache et al.) exposing a tightly scoped virtual device model—`virtio-block`, `virtio-net`, `virtio-vsock` (a direct host-to-guest socket channel bypassing TCP/IP), `virtio-balloon`, `virtio-rng`, `virtio-pmem`, `VMGenID` (Virtual Machine Generation ID for clone-event notification), `VMClock` (for host-to-guest clock synchronization), serial UART, and minimal keyboard/GPIO. On baseline hardware (minimal guest kernel/rootfs, local NVMe), it achieves ~125 ms cold kernel boot and ~5 MiB VMM memory overhead per microVM, ships with a `jailer` wrapper (chroot, cgroups, seccomp, dropped privileges), and exposes native snapshot/restore over a Unix-socket REST API.
* **Cloud Hypervisor** (`Apache-2.0` / `BSD-3-Clause`): Built on the modular `rust-vmm` crate ecosystem, trading a slightly broader device model than Firecracker for cloud-native primitives: `virtio-fs` shared directory mounts, `virtio-mem` hot-pluggable memory, live migration, and **PCI/VFIO** (Virtual Function I/O, direct kernel-mediated PCI hardware passthrough to a guest VM) device passthrough for GPU-attached workloads. *(Operational note: whole-GPU VFIO passthrough breaks sub-second ephemeral multiplexing and host density due to exclusive PCI locks and reset latency—reserve it for dedicated long-lived GPU sandboxes or hardware-partitioned MIG/SR-IOV slices, and keep short-lived code sandboxes CPU-only calling remote inference APIs via an egress proxy.)*
* **Kata Containers** (`Apache-2.0`): Bridges OCI/CRI container orchestration (`containerd` / Kubernetes `RuntimeClass`) directly to hardware-isolated VMs, driving `Cloud Hypervisor`, `Firecracker`, `Dragonball`, or `QEMU` underneath so platform teams schedule hardware-isolated sandboxes with standard Kubernetes Pod manifests.
* **Microsandbox** (`Apache-2.0`): A local-first, self-hosted Rust microVM runtime powered by **`libkrun`** (`Apache-2.0`, with its bundled guest kernel firmware `libkrunfw` under `GPL-2.0`) that runs across both **Linux KVM** and **macOS Apple Silicon (`Hypervisor.framework`)**. It boots OCI images inside isolated Linux microVMs in under ~100 ms (with pre-pulled images on local SSD) and exposes embeddable SDKs (TypeScript, Python, Rust, Go) plus native **Model Context Protocol (MCP)** integration without requiring an external cloud control plane.

### 5. Traditional Full Virtual Machines (`QEMU` + KVM)

* **Mechanism:** Full VMs emulate complete PC hardware topologies, arbitrary operating systems (Windows, BSD, legacy Linux kernels), and full PCI/ACPI hierarchies over KVM.
* **Trade-Off:** Their large C emulation attack surface, heavier RAM overhead, and multi-second boot times make them poorly suited as a high-churn, sub-second ephemeral compute primitive unless non-Linux or legacy OS compatibility is explicitly required.

---

## 3. Ephemeral Lifecycle, Programmable Control Planes & Warm Pools

An isolated hypervisor alone is not yet a developer-ready sandbox primitive. Applications—especially LLM agents and interactive playgrounds—require a **programmable control plane** capable of provisioning a sandbox on demand, installing runtime packages (`pip`, `npm`, `cargo`, `apt`), running arbitrary shell commands with streaming `stdout`/`stderr`, performing file read/write I/O, supervising detached background processes, and enforcing hard execution TTLs.

### Control-Plane Patterns in Pure Open Source

| Control-Plane Layer | Pure-OSS Implementation | Primary API Surface | Core Capabilities |
| :--- | :--- | :--- | :--- |
| **Low-Level VMM API** | **Firecracker** / **Cloud Hypervisor** (`Apache-2.0`) | Local Unix-socket HTTP REST API + `virtio-vsock` guest agent | Fine-grained vCPU/RAM config, block/net attachment, pause/snapshot/resume, rate-limited I/O. Requires custom host orchestrator and guest exec daemon. |
| **Embeddable Agent Runtime** | **Microsandbox** (`Apache-2.0`) | Embeddable SDKs (Python, TypeScript, Rust, Go), JSON-RPC, **MCP server** (`microsandbox-mcp`) | One-call OCI microVM lifecycle, shell `exec`, file I/O, detached sessions, secret proxy injection, live fork/snapshot. |
| **Kubernetes-Native Sandbox Orchestrator** | **Kubernetes Agent Sandbox** (`kubernetes-sigs/agent-sandbox`, `Apache-2.0`) | Core CRD `Sandbox` (`agents.x-k8s.io`) + extensions `SandboxTemplate`, `SandboxWarmPool`, `SandboxClaim` (`extensions.agents.x-k8s.io`) | Declarative blueprints pinned to `RuntimeClass` (`kata-clh` / `gvisor`), pre-warmed pod pools for sub-second claims, cold-start fallback, lifecycle TTL reclamation. |
| **Standard Container Plumbing** | **containerd** (`Apache-2.0`) + **CRI / OCI Runtime Spec** | gRPC CRI API / `ctr` / OCI `config.json` | Image pulling, snapshotter layering, `RuntimeClass` dispatch to `kata-runtime` or `runsc`, exec/attach streams, cgroup accounting. |

### Declarative Control-Plane Blueprint (`kubernetes-sigs/agent-sandbox`)

To ground how a Kubernetes-native control plane wires hardware isolation, warm pools, and resource caps declaratively, the snippet below defines a `SandboxTemplate` pinned to Kata Containers with Cloud Hypervisor (`kata-clh`) paired with a `SandboxWarmPool`:

```yaml
apiVersion: extensions.agents.x-k8s.io/v1alpha1
kind: SandboxTemplate
metadata:
  name: python-agent-sandbox
  namespace: untrusted-sandboxes
spec:
  podTemplate:
    metadata:
      labels:
        sandbox-profile: python-agent
    spec:
      runtimeClassName: kata-clh          # Hardware-isolated microVM via Kata + Cloud Hypervisor
      automountServiceAccountToken: false # Zero ambient Kubernetes API credentials
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: sandbox
          image: registry.internal/sandboxes/python-3.12@sha256:9f86d081884c...
          resources:
            requests: { cpu: "500m", memory: "512Mi" }
            limits:   { cpu: "2",    memory: "1Gi", ephemeral-storage: "2Gi" }
---
apiVersion: extensions.agents.x-k8s.io/v1alpha1
kind: SandboxWarmPool
metadata:
  name: python-agent-warm-pool
  namespace: untrusted-sandboxes
spec:
  replicas: 10
  sandboxTemplateRef:
    name: python-agent-sandbox
```

Callers then request an isolated instance via a `SandboxClaim` (which binds a ready `Sandbox` from `python-agent-warm-pool` with a hard lifecycle TTL and falls back to cold creation if the pool drains).

### End-to-End Ephemeral Execution Flow

The sequence below illustrates how a programmable sandbox control plane pairs pre-warmed microVMs (or lazy snapshots), a guest `virtio-vsock` exec agent, a host-side **Envoy Proxy** (`Apache-2.0`) credential broker, and short-lived credentials to serve an AI agent or playground request safely:

```mermaid
sequenceDiagram
    autonumber
    participant Caller as AI Agent / App Control Plane
    participant CP as Sandbox Orchestrator<br/>(Agent Sandbox / Microsandbox)
    participant Pool as Warm Pool / Snapshot Store<br/>(CoW Rootfs + VM State)
    participant VM as Ephemeral MicroVM<br/>(Guest Kernel + vsock Agent)
    participant Proxy as Host Egress Proxy<br/>(Envoy Proxy)
    participant IdP as Ephemeral Identity Issuer<br/>(SPIFFE/SPIRE or OIDC)

    Caller->>CP: Request sandbox (image, CPU/RAM cap, TTL, policy)
    CP->>Pool: Claim warm microVM or restore MAP_PRIVATE snapshot
    Pool-->>VM: Bind writable CoW overlay + trigger VMGenID reseed & VMClock sync
    opt Authenticated external API access required
        CP->>IdP: Mint short-lived, least-privilege token (TTL <= session)
        IdP-->>CP: Scoped OIDC JWT / SPIFFE SVID
        CP->>Proxy: Bind scoped credential to session route (never in guest env)
    end
    Caller->>CP: Exec commands, install packages, read/write files, start bg proc
    CP->>VM: Stream commands & file I/O over virtio-vsock (no SSH needed)
    opt Allowlisted external API call
        VM->>Proxy: Plain local HTTP call over vsock/loopback shim
        Proxy-->>VM: Upgrades to TLS + injects scoped token on wire
    end
    VM-->>Caller: Stream bounded stdout, stderr, exit code, validated artifacts
    opt Persist workspace for follow-up turn
        CP->>Pool: Pause VM & commit CoW disk delta / CSI VolumeSnapshot
    end
    CP->>VM: Kill process tree, destroy microVM, shred CoW scratch layer
```

Notice two high-leverage architectural choices in this flow:

1. **Communicating Over `virtio-vsock` (`AF_VSOCK`) Instead of Guest SSH/TCP:** Routing control-plane commands (`exec`, file upload/download, process signals) over **`AF_VSOCK`** (a direct virtual-socket address family between host and guest that bypasses TCP/IP networking entirely) allows a sandbox to run with **zero guest network interfaces** (completely air-gapped compute) while still supporting full programmatic control, streaming logs, and file transfers.
2. **Reverse-Proxy Credential Brokering vs. TLS-Terminating Forward Proxies:** Never inject raw third-party API keys into guest environment variables (where prompt-injected code simply prints `env`). Instead, terminate outbound policy in a pure-OSS L7 proxy such as **Envoy Proxy** (`Apache-2.0`) using one of two distinct patterns:
   * **Host-Side Reverse-Proxy Credential Brokering (Preferred):** The guest calls a local plain-HTTP shim over loopback or `virtio-vsock` (e.g., `http://127.0.0.1:8080/github/...`), and host-side Envoy upgrades the request to outbound TLS and injects the scoped **SPIFFE/SPIRE** or OIDC token (see [Sandbox and Ephemeral Identity Primitives](sandbox-ephemeral-identity-primitive.md)) strictly for that allowlisted upstream. This avoids installing custom root CAs inside the guest and never breaks SDK certificate pinning.
   * **TLS-Terminating Forward Proxy (When Arbitrary HTTPS Inspection Is Mandatory):** Intercepting general HTTPS traffic requires injecting a custom enterprise CA root into the guest trust store (MITM CA lifecycle management) and will break tools or language SDKs that enforce strict TLS certificate pinning. Use it only when arbitrary third-party HTTPS allowlisting is unavoidable, and isolate its CA key strictly to ephemeral sandboxes.

---

## 4. Filesystem Snapshotting, Memory Cloning & Persistence

Pure ephemerality is fast for stateless one-shot scripts, but multi-turn AI coding agents, interactive playgrounds, and iterative build pipelines frequently need to **preserve state across turns**—for example, keeping a 600 MB `node_modules` directory, a compiled Rust `target/` cache, or a configured Python virtual environment ready without re-downloading dependencies on every invocation.

Because a tampered base image or golden snapshot compromises *every* microVM cloned from it, enforce **supply-chain verification before baking**: sign and attest base OCI images and rootfs builds with pure-OSS **`Sigstore` / `Cosign`** (`Apache-2.0`), and verify image digests before promoting templates into shared snapshot caches or warm pools.

Pure open-source platforms combine three complementary snapshotting mechanisms:

### 1. Full MicroVM Memory & State Snapshots (`Firecracker` / `Cloud Hypervisor`)

Rather than booting Linux and initializing a language runtime from scratch, the platform boots a template microVM once, warms the runtime (e.g., loads Python + `numpy`/`pandas` into RAM), pauses vCPUs, and serializes:

* **Memory Image (`mem_file_path`, e.g., `vm.mem`):** Raw guest physical RAM dump.
* **VM State (`snapshot_path`, e.g., `vm.state`):** Serialized vCPU registers, KVM state, and minimal `virtio` device states.
* **Synchronized Block Device:** Flushed root filesystem image.

Firecracker supports two complementary memory-restore and snapshotting mechanics:

* **`MAP_PRIVATE` File-Backed Restore & Differential (`Diff`) Snapshots:** Mapping `mem_file_path` with Linux **`MAP_PRIVATE`** (a copy-on-write memory mapping where pages are shared read-only until a process writes to them) faults pages lazily on demand only when guest code reads or writes them, cutting restore latency from hundreds of milliseconds to single-digit or low tens of milliseconds. For iterative agent turns, **differential (`Diff`) snapshots** track dirty memory pages via KVM dirty-page logging so subsequent checkpoints serialize only modified pages rather than the full RAM dump.
* **`userfaultfd` (`uffd`) Lazy-Paging Backend:** Configuring `mem_backend` with `Uffd` delegates guest page faults to a custom host user-space handler, enabling network-streamed lazy loading, custom prefetching heuristics, or per-tenant memory accounting without storing the entire `vm.mem` file locally beforehand.
* **Cross-Host CPU Templates:** To restore memory snapshots reliably across heterogeneous bare-metal CPU steppings, normalize exposed CPUID and MSR features using **Firecracker CPU templates** (`T2`, `C3`, or custom JSON CPU templates) so a binary paused on a newer CPU stepping never attempts an unsupported instruction after resuming on an older host.

### 2. Copy-on-Write (CoW) Rootfs Overlays

Every sandbox needs a writable root filesystem that can be created instantaneously and discarded cleanly without mutating the golden base image:

* **`dm-thin` (Linux devicemapper thin provisioning, `GPL-2.0`):** In-tree kernel driver that creates block-level CoW snapshots backed by a thin pool, exposing a clean virtual block device directly to `virtio-block` inside Firecracker or Cloud Hypervisor.
* **`Btrfs` (`GPL-2.0`) & `OpenZFS` (`CDDL-1.0`) Clones:** Subvolume or dataset snapshots provide fast, space-efficient per-sandbox writable clones with hard per-sandbox disk quotas. Note the operational trade-off: `Btrfs` and `dm-thin` are in-tree Linux kernel subsystems, whereas `OpenZFS` (`CDDL-1.0`) relies on an out-of-tree kernel module (typically built via DKMS), introducing extra host-kernel upgrade coupling and testing during Linux security updates.
* **`OverlayFS` + `virtio-fs`:** Merges read-only OCI image layers with an ephemeral upper writable directory, well suited to `Cloud Hypervisor` and `Kata Containers`. **Important storage compatibility note:** Because **Firecracker does not support `virtio-fs`**, pairing Kata Containers with Firecracker requires switching `containerd` from the default `overlayfs` snapshotter to the **`devmapper` thin-pool block snapshotter** (unlike Kata + Cloud Hypervisor or QEMU, which use `virtio-fs`).

### 3. Kubernetes Warm Pools & CSI VolumeSnapshots

In Kubernetes environments running `kubernetes-sigs/agent-sandbox`, **`SandboxWarmPool`** keeps pre-initialized pods ready for immediate binding via **`SandboxClaim`**. To persist workspace artifacts across claims or hibernate an idle agent session to zero compute, pair the sandbox workspace mount with standard **Kubernetes CSI `VolumeSnapshot`** resources backed by pure open-source distributed storage (**Ceph RBD**, **Longhorn**, or **OpenEBS**).

> [!WARNING]
> **Critical Security Pitfall — Snapshot Clone Entropy Collisions & Stale Clocks:** Restoring multiple microVMs from a single memory snapshot causes every clone to inherit an identical in-memory **CSPRNG** (cryptographically secure pseudorandom number generator) state, cached UUIDs, TLS session tickets, and a frozen wall clock.
>
> * **Architecture-Specific `VMGenID` Kernel Requirements:** **`VMGenID`** (Virtual Machine Generation ID—a virtual device notifying the guest kernel when a VM is cloned or restored) requires Linux guest kernel **`>= 5.18`** on **`x86_64`** (exposed via ACPI), whereas **`aarch64`/ARM64** Firecracker guests expose `VMGenID` via DeviceTree and require Linux **`>= 6.10`** (or backported DeviceTree patches).
> * **Post-Resume Race Window & Userspace Buffers:** Even with `VMGenID` enabled, vCPUs resume before the guest interrupt handler completes kernel CSPRNG reseeding, and userspace cryptographic libraries or TLS stacks (OpenSSL, language runtime PRNGs) often retain buffered random state unaffected by kernel reseeding. Never generate secrets, nonces, or session IDs prior to taking the golden snapshot, wait for the guest `VMGenID` generation counter to advance before dispatching tenant work, and explicitly initialize or reseed userspace crypto state post-resume.
> * **Wall-Clock Jump Hygiene (`VMClock`):** Resuming a snapshot hours or days old leaves the guest clock behind real time, breaking TLS certificate validity windows and OIDC `nbf`/`exp` token verification. Enable Firecracker's **`VMClock`** device (or explicitly synchronize guest time over `vsock` immediately upon resume) before executing network or auth operations.

---

## 5. Nested Container Execution Inside Hardware-Isolated Sandboxes

Complex workflows—such as an AI agent spinning up an integration test stack (`PostgreSQL` + `Valkey` + app service), or a CI pipeline building OCI container images from untrusted repositories—often need to **run containers inside a sandbox**.

### Why Host-Socket Mounting Fails

Passing a host container daemon socket into a sandbox or running a `--privileged` container-in-container on a shared host kernel effectively hands root access on the host node to untrusted code. Any container breakout or malicious volume mount (`-v /:/host`) compromises the entire cluster immediately.

### The Pure Open-Source Nested Pattern: Rootless OCI Inside a MicroVM

Hardware-isolated microVMs solve this cleanly because **each sandbox already owns a dedicated Linux guest kernel**:

```mermaid
flowchart TD
    subgraph Host["Host Node (Trusted Infrastructure)"]
        HK["Host Linux Kernel + KVM Module"]
        VMM["Unprivileged VMM Process (jailer / seccomp / cgroups v2)"]
        subgraph Boundary["Hardware Virtualization Boundary (VT-x / AMD-V / ARMv8 EL2)"]
            GK["Dedicated Guest Linux Kernel (Isolated per Sandbox)"]
            VSOCK["Guest vsock Exec Daemon (Non-root / Separated UID)"]
            subgraph Nested["Rootless Nested Containers (User Namespaces + Native OverlayFS)"]
                C1["Podman / Buildah Build Step"]
                C2["Ephemeral Integration DB (PostgreSQL / Valkey)"]
            end
        end
    end

    HK --> VMM
    VMM --> Boundary
    GK --> VSOCK
    GK --> Nested
```

> [!IMPORTANT]
> **No Nested KVM (`nested=1`) Required:** Running OCI containers inside a microVM does **not** require nested hardware virtualization. Standard Linux containers rely purely on Linux kernel namespaces, cgroups v2, and overlay filesystems—all of which execute natively inside the microVM's guest kernel at Level 1 virtualization without invoking KVM inside the guest.

* **Daemonless, Rootless OCI Tooling & Native OverlayFS:** Inside a Firecracker, Cloud Hypervisor, or Kata Containers guest, run **Podman** (`Apache-2.0`) for container execution and compose stacks, and **Buildah** (`Apache-2.0`) for building OCI images without a rootful background daemon (or rootless **`containerd`** + **`runc`** when CRI/OCI daemon semantics are required). On Linux guest kernels **`>= 5.11` / `>= 5.13`**, native rootless `overlayfs` works directly inside user namespaces without FUSE overhead, relegating `fuse-overlayfs` to a fallback for legacy kernels.
* **Defense-in-Depth for the Guest Control Plane:** Running nested containers *rootless* inside the microVM is not redundant with KVM isolation. If untrusted build instructions run as `root` inside the guest, they could tamper with or spoof the guest's `virtio-vsock` exec daemon; keeping nested workloads unprivileged inside user namespaces protects the guest exec agent as well as trapping any guest-kernel escape inside the hardware KVM boundary.

---

## 6. Core Workload Patterns & Separation from Application Hosting

### Mapping Core Workloads to Sandbox Controls

1. **Autonomous AI Agents & Code Verification:** LLMs generate Python, Bash, TypeScript, or SQL to analyze datasets, reproduce bugs, execute unit tests, or scaffold applications. Exposing a sandbox control plane over **MCP** (see [Tools in AI: The Rise of MCP and the Future of Agentic Systems](../ai/tools-in-ai-mcp-and-future.md)) provides fast, repeatable execution feedback. However, beware the **false-confidence trap**: agent-generated code and tests can pass inside a sterile, heavily mocked sandbox while still violating real production invariants, concurrency behaviors, or schema subtleties. Treat sandbox verification as a first filter paired with explicit **human-in-the-loop (HITL)** review and promotion gates (see [Human in the Loop (HITL) AI](../ai/human-in-the-loop.md)).
2. **Interactive Code Playgrounds & Live UI Builders:** Educational platforms, API documentation sandboxes, and browser-based prototyping studios compile and run user-authored code in isolated sessions, tearing down idle environments automatically to keep unit costs bounded (see [From Source to Sandbox: Decoupling the Modern Open-Source Code Editor](../tools/decoupling-modern-code-editor.md)).
3. **Untrusted CI/CD & Dependency Auditing:** Evaluating external pull requests, running `npm install` / `pip install` post-install scripts from unverified third-party packages, or executing protocol fuzzers inside single-use sandboxes prevents supply-chain compromises from persisting into shared CI caches or build runners (see [Architecting High-Throughput API Gateways for Device Certification and Innovation Sandboxes](../devops/high-throughput-api-gateways-device-certification-sandboxes.md)).

### Architectural Separation: Untrusted Compute Sandboxes vs. Application Hosting

An ephemeral compute sandbox is **not** a web hosting tier, and conflating the two creates severe blast-radius and routing hazards. User-facing applications and ephemeral PR preview environments require durable TLS ingress, CDN/edge caching, predictable DNS routing, and Git-tracked declarative promotion—whereas compute sandboxes execute arbitrary untrusted code that must remain strictly quarantined from production ingress, routing tables, and shared secrets.

```mermaid
flowchart TB
    subgraph UntrustedPlane["Untrusted Ephemeral Compute Plane (Quarantined)"]
        direction TB
        Agent["AI Agent / Playground / CI Trigger"] --> Orch["Sandbox Control Plane<br/>(Agent Sandbox / Microsandbox)"]
        Orch -->|"virtio-vsock"| KVM["MicroVM Pool<br/>(Firecracker / Cloud Hypervisor / Kata)"]
        KVM -->|"Default-Deny Egress"| Egress["Envoy Proxy Allowlist + Cilium / nftables<br/>(Blocks RFC 1918, CGNAT, IPv4/IPv6 Metadata)"]
        SPIRE["SPIFFE/SPIRE / OIDC"] -.->|"Short-lived scoped token"| Egress
    end

    subgraph HostingPlane["Trusted Application Hosting & Preview Plane (GitOps)"]
        direction TB
        Git["Audited Git Repo / PR Branch"] --> GitOps["Argo CD / Flux<br/>(Declarative Reconciliation)"]
        GitOps --> AppCluster["Kubernetes App & Preview Namespaces"]
        Users["End Users / Reviewers"] --> GW["Envoy Gateway / Kubernetes Gateway API<br/>(TLS + Per-PR Routes)"]
        GW --> AppCluster
    end

    UntrustedPlane -.->|"HITL Artifact Promotion Only<br/>(Signed OCI Image / Reviewed PR Diff)"| Git
```

In a pure open-source stack, keep these planes physically or cluster-level separated:

* **Trusted Hosting & Preview Environments:** Deploy self-hosted ephemeral PR previews on **Kubernetes** (`Apache-2.0`) using **Argo CD** (`Apache-2.0`) or **Flux** (`Apache-2.0`) ApplicationSets/Kustomizations fronted by **Envoy Gateway** (`Apache-2.0`) implementing the **Kubernetes Gateway API** (`Apache-2.0`).
* **Promotion Boundary:** Code generated or verified inside an untrusted compute sandbox crosses into the hosting plane **only** as an audited source diff (a human-reviewed pull request) or a signed, scanned artifact—never by exposing a live untrusted sandbox's internal port directly onto a shared production domain or shared cookie origin, which opens cross-origin session hijacking and credential theft (see [CORS, CORB, and ORB: How Modern Browsers Enforce Cross-Origin Isolation](../frontend/cors-corb-and-orb-browser-isolation.md)).

### Why Teams Break These Rules in Practice (and a Bounded Escape Hatch)

Strict architectural boundaries erode under real organizational pressure: product managers demand **one-click interactive previews** of AI-generated web apps without waiting for a GitOps PR pipeline, and developers frustrated by strict default-deny egress silently widen allowlists to wildcard `*` to unblock `npm`/`pip` installs.

* **Bounded Preview Escape Hatch:** When interactive previews of untrusted sandbox output are a hard product requirement, route them through a **dedicated, throwaway preview apex (`eTLD+1`) domain** (completely distinct from every production domain and cookie scope—e.g., `*.sandbox-preview.example-ephemeral.org` with per-session subdomains), enforce strict short TTLs, inject a restrictive `Content-Security-Policy: sandbox` header at Envoy Gateway, strip all cookies and auth headers, and apply tight response-size and rate caps.
* **Preventing Wildcard Egress Drift:** Instead of loosening egress to `*`, host internal pure-OSS artifact mirrors/caches (for PyPI, npm, crates, and OCI registries) reachable via narrow allowlist rules, and make temporary domain exceptions time-bounded and auditable in Git.

---

## 7. Pure Open-Source NFR & Trade-Off Comparison Matrix

Sandbox runtimes represent fundamentally different points in the security-versus-latency-versus-compatibility space. The latency and RAM figures below assume a baseline of minimal guest kernels/rootfs, pre-pulled images, and local NVMe storage (real-world numbers vary with image size, guest init work, and storage media).

| Pure-OSS System *(License)* | Isolation Boundary | Cold / Warm Startup | RAM Overhead | Linux & Syscall Compat | Nested OCI Support | Snapshot / Clone | Best-Fit Workload |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **runc / crun** *(Apache-2.0; GPL-2.0+ / LGPL-2.1+)* | Shared host kernel (namespaces, cgroups, seccomp) | ~10–50 ms | ~1–5 MiB | 100% native Linux | Unsafe on shared host | `OverlayFS` layers | Trusted internal services (**not** untrusted code) |
| **Wasmtime + WASI 0.2/0.3** *(Apache-2.0 WITH LLVM-exception)* | Linear memory guard pages + WASI capabilities | < 1–5 ms (AOT) | Tens of KiB–few MiB | Wasm/WASI + native async (`0.3`); no ELF/shell | None | Memory pooling / pre-init | High-density plugins, filters, deterministic transforms |
| **gVisor (`runsc`)** *(Apache-2.0)* | User-space Go kernel (Sentry `systrap` + `directfs`) | ~50–150 ms | ~15–30 MiB | High; heavy syscall/IO slower; no kmods | Documented `Moby`/`dockerd` (`--net-raw`, `--iptables=false`, `--allow-packet-socket-write` v28+); partial/experimental rootless `Podman` | `runsc checkpoint/restore` | Untrusted containers on cloud VMs **without** `/dev/kvm` |
| **Firecracker** *(Apache-2.0)* | KVM microVM + guest kernel (minimal `virtio` set) | ~125 ms / ~5–20 ms snap | ~5 MiB VMM + guest | Full Linux ELF & POSIX | Strong (rootless `Podman`/`Buildah`) | `MAP_PRIVATE`, `uffd`, `Diff` + CoW block | High-density bare-metal serverless & bespoke fleets |
| **Cloud Hypervisor** *(Apache-2.0 / BSD-3-Clause)* | KVM microVM (`rust-vmm`) | ~150–300 ms / fast snap | ~10–25 MiB + guest | Full Linux + `virtio-fs`, VFIO PCI/GPU | Strong (rootless OCI + `virtio-fs`) | Snapshot/restore + live migration | Dedicated GPU/VFIO sandboxes, `virtio-fs` workspaces |
| **Kata Containers** *(Apache-2.0)* | KVM microVM per Pod via CRI `RuntimeClass` | ~200–500 ms / faster templated | ~30–100 MiB (VMM-dep.) | Full Linux inside K8s Pods (`devmapper` req. w/ Firecracker) | Strong (rootless OCI in Pod VM) | VM templating + CSI `VolumeSnapshot` | Kubernetes teams needing drop-in VM isolation |
| **Microsandbox** *(Apache-2.0; `libkrunfw` GPL-2.0)* | MicroVM via `libkrun` (Linux KVM & macOS Apple Silicon) | < 100 ms cold | Minimal `libkrun` footprint | Full OCI Linux & POSIX shells | Supported inside microVM | Live snapshot & fork in SDK | Self-hosted AI agents, local-first & MCP backends |
| **K8s Agent Sandbox** *(Apache-2.0)* | K8s control plane (`Sandbox` + `SandboxWarmPool`) | Sub-second warm claim | Underlying `RuntimeClass` + pool | Matches `RuntimeClass` (`Kata`/`gVisor`) | Matches `RuntimeClass` | `SandboxWarmPool` + CSI snapshots | Multi-tenant K8s platforms running stateful agents |

### Warm-Pool Capacity Economics

Pre-warmed pools (`SandboxWarmPool`) trade **memory efficiency for claim latency**: every idle warm microVM reserves physical RAM and ties up bare-metal capacity ceilings even when traffic is quiet. During bursty LLM agent concurrency spikes, warm pools can drain faster than replacements boot. Budget explicitly for this idle RAM tax, configure **burst spillover queueing with automatic cold-start fallback**, and scale warm-pool watermarks dynamically based on p95 claim rate rather than static peak allocation.

### Runtime Selection Decision Tree

```mermaid
flowchart TD
    Start["Untrusted Workload to Sandbox"] --> Q1{"Trusted first-party<br/>code only?"}
    Q1 -->|"Yes"| R1["Hardened OCI Container<br/>(runc / crun + seccomp + non-root)"]
    Q1 -->|"No (Untrusted / AI / User)"| Q2{"Needs arbitrary Linux ELF,<br/>POSIX shell, or native C?"}
    Q2 -->|"No (Wasm/WASI sufficient)"| R2["Wasmtime + WASI 0.2 / 0.3<br/>(Sub-ms, zero KVM, highest density)"]
    Q2 -->|"Yes"| Q3{"Host has /dev/kvm<br/>or Apple Hypervisor.framework?"}
    Q3 -->|"No (Standard cloud VMs)"| R3["gVisor (runsc + systrap/directfs)<br/>(User-space kernel, no KVM needed)"]
    Q3 -->|"Yes"| Q4{"Needs dedicated VFIO GPU<br/>or virtio-fs host mounts?"}
    Q4 -->|"Yes"| R4["Cloud Hypervisor<br/>(or Kata + Cloud Hypervisor)"]
    Q4 -->|"No"| Q5{"Orchestration target<br/>& scale?"}
    Q5 -->|"Local-first / embeddable<br/>single-node MCP"| R5["Microsandbox (libkrun)"]
    Q5 -->|"Multi-node Kubernetes<br/>declarative ops"| R6["Kata Containers +<br/>kubernetes-sigs/agent-sandbox"]
    Q5 -->|"Bare-metal fleet,<br/>1000s/min, <50 ms resume"| R7["Firecracker Fleet<br/>(MAP_PRIVATE / uffd + dm-thin)"]
```

---

## 8. Failure Modes, Security Edge Cases & Operational Pitfalls

Even hardware-virtualized sandboxes fail in production if surrounding host, storage, and network controls are neglected. Design explicitly for these failure modes:

### 1. Snapshot Entropy Collisions, `VMGenID` Races & Stale Clocks
* **Risk:** Cloning N microVMs from one warm memory image duplicates kernel PRNG pools, userspace TLS/crypto buffers, cached UUIDs, and a stale wall clock—causing nonce reuse, key collisions, or broken TLS/OIDC `nbf`/`exp` checks.
* **Mitigation:** Run Linux guest kernels `>= 5.18` on `x86_64` (ACPI `VMGenID`) and `>= 6.10` on `aarch64` (DeviceTree `VMGenID`). Never generate secrets before snapshotting, wait for `VMGenID` generation advancement post-resume before starting tenant work, reinitialize userspace PRNGs, and synchronize time via `VMClock` or `vsock`.

### 2. Egress SSRF, IPv6/CGNAT Bypasses & HTTP `CONNECT` Tunneling
* **Risk:** A microVM prevents host-kernel breakout, *not* outbound network attacks. Blocking only IPv4 `169.254.169.254` and RFC 1918 still leaves **IPv6 metadata endpoints (`fd00:ec2::254`)**, link-local (`fe80::/10`), ULA (`fc00::/7`), IPv4-mapped IPv6 (`::ffff:169.254.169.254`), and CGNAT (`100.64.0.0/10`) exposed—while an unrestricted HTTP `CONNECT` proxy lets guests tunnel arbitrary TCP traffic to internal ports or exploit **DNS rebinding** (where a hostname initially resolves to an allowed public IP, then re-resolves to a private IP on the follow-up connection).
* **Mitigation:** Enforce default-deny egress at the host bridge/CNI layer via **Cilium** (`Apache-2.0`/`GPL-2.0`) or **`nftables`** (`GPL-2.0`) blocking all private, link-local, CGNAT, and IPv6 metadata CIDRs (or disable guest IPv6 entirely). Route approved domains through **Envoy Proxy**, resolve DNS outside the sandbox with post-resolution IP validation, and restrict HTTP `CONNECT` strictly to allowlisted ports (e.g., `443`) and verified public IPs.

### 3. Egress Proxy SPOF & Credential-Broker Blast Radius
* **Risk:** Centralizing all outbound sandbox traffic and secret injection through a host-side proxy turns that proxy into both a single point of failure (stalling every sandbox on crash) and a high-value target if misconfigured with broad ambient credentials.
* **Mitigation:** Run Envoy Proxy as a per-node DaemonSet or HA replica set with circuit breakers, never store long-lived admin secrets in proxy config, and bind only short-lived, session-scoped `SPIFFE/SPIRE` or OIDC credentials to explicit per-sandbox routes.

### 4. Guest-to-Control-Plane DoS & Unsafe Artifact Extraction Over `virtio-vsock`
* **Risk:** An adversarial guest can flood `stdout`/`stderr` at gigabytes per second, open rapid file I/O loops, or send malformed/oversized JSON-RPC/MCP frames over `virtio-vsock` to exhaust host orchestrator memory. Similarly, extracting guest-produced archives onto host storage exposes the host to zip-slip path traversal (`../../`) or malicious symlinks.
* **Mitigation:** Enforce strict per-stream byte caps and rate limits on `stdout`/`stderr` and file I/O in the host `vsock` demultiplexer, reject oversized or schema-invalid agent frames, and during artifact extraction reject symlinks/device nodes while canonicalizing every output path inside a quarantined host staging directory.

### 5. Host OOM-Killer Cascades Under `MAP_PRIVATE` Memory Overcommit
* **Risk:** Shared `MAP_PRIVATE` memory cloning encourages aggressive host RAM overcommit, but if concurrent sandboxes dirty memory pages simultaneously, physical RAM consumption spikes abruptly—triggering the host Linux OOM-killer, which can terminate the VMM control plane or healthy sibling microVMs.
* **Mitigation:** Bound every VMM process with strict cgroup v2 `memory.max`, reclaim idle guest pages with `virtio-balloon` or `virtio-mem`, reserve dedicated host OS memory headroom, and protect control-plane daemons with negative `oom_score_adj`.

### 6. CoW Data & `dm-thin` Metadata-Pool Exhaustion + Page-Fault Storms
* **Risk:** A single `dd if=/dev/urandom` loop can exhaust shared CoW data capacity; worse, heavy snapshot churn can exhaust the **`dm-thin` metadata pool** *independently* of per-sandbox data quotas, forcing the entire host thin pool read-only and stalling every co-located microVM. Separately, placing `MAP_PRIVATE` `vm.mem` snapshots on remote network storage causes severe tail-latency storms when faulting hundreds of 4 KB pages over the network.
* **Mitigation:** Enforce per-sandbox block/filesystem quotas (`dm-thin` device caps or `Btrfs`/`OpenZFS` quotas), rate-limit `virtio-block` IOPS, monitor `dm-thin` metadata utilization separately with auto-extend and aggressive snapshot reclamation, and stage hot `vm.mem` snapshots strictly on local NVMe SSDs. Remember that Kata + Firecracker requires `containerd`'s `devmapper` snapshotter (not `overlayfs`), and OpenZFS (`CDDL-1.0`) requires DKMS kernel-module rebuild validation on host kernel upgrades.

### 7. CPU Side Channels, Cross-Tenant Page-Cache Timing & Noisy Neighbors
* **Risk:** On bare-metal multi-tenant hosts, Simultaneous Multithreading (SMT / Hyper-Threading) exposes sibling hardware threads to microarchitectural side channels. Additionally, when adversarial tenants share a single host-cached golden `vm.mem` file via `MAP_PRIVATE`, page-fault timing can leak whether another tenant touched specific pages.
* **Mitigation:** Disable SMT on untrusted sandbox worker nodes—or enforce Linux **`PR_SCHED_CORE`** (core scheduling, which prevents processes in different trust domains from sharing physical hyperthread siblings)—pin vCPU quotas via cgroups v2, enable kernel speculative-execution mitigations, and isolate golden snapshot pools per tenant or trust tier for high-assurance workloads.

### 8. Nested Virtualization Unavailability & Heterogeneous CPU Steppings
* **Risk:** KVM microVMs (`Firecracker`, `Cloud Hypervisor`, `Kata`) require `/dev/kvm`, which standard virtualized cloud instances frequently omit or penalize heavily. Across bare-metal nodes, restoring a memory snapshot captured on one CPU stepping onto an older CPU stepping can trigger illegal-instruction crashes.
* **Mitigation:** Provision bare-metal worker nodes for production KVM microVM fleets, normalize CPUID/MSR exposure with Firecracker CPU templates (`T2`/`C3`/custom) across heterogeneous hardware, or explicitly fall back to **`gVisor`** or **`Wasmtime`** on non-KVM cloud VMs.

### 9. Zombie Background Processes & Warm-Pool Drift
* **Risk:** When sandbox APIs allow detached background processes (such as an agent's test HTTP server), client disconnects leave orphaned microVMs holding memory indefinitely. Meanwhile, long-lived warm pools silently drift onto unpatched guest kernels or base images.
* **Mitigation:** Enforce hard wall-clock TTLs and idle-reaper timeouts strictly at the host orchestrator—never trust guest-side timers. Pin `SandboxTemplate` images to immutable `Cosign`-verified SHA-256 digests and automate warm-pool rolling drains whenever base images or guest kernels are patched.

---

## 9. When NOT to Build a MicroVM Fleet, Progressive Adoption & Human Context

Operating a custom multi-tenant microVM platform is non-trivial infrastructure engineering. Treat isolation depth as a proportional engineering decision rather than an ideological badge.

### When a Full MicroVM Fleet Is Over-Engineered

* **Trusted First-Party Workloads:** Internal batch jobs or microservices written, reviewed, and deployed by your own team do not need microVM overhead; hardened rootless OCI containers with read-only root filesystems, dropped capabilities, and strict network policies suffice.
* **Purely Deterministic, Stateless Code Transforms:** User-defined data filters, template evaluators, or webhook transformers that do not need a Linux shell or native C libraries belong in **Wasmtime** (microsecond startup, tiny memory footprint, zero KVM dependency) rather than a Linux VM.
* **Small Teams Without Bare-Metal / Linux Kernel Bandwidth:** Running bespoke Firecracker orchestration means maintaining custom guest Linux kernel builds, initrd/rootfs pipelines, KVM host upgrades, thin-pool storage monitoring, and `vsock` guest agents. A two-engineer product team will spend more time fighting kernel regressions than shipping features.
* **Short-Lived AI Sandboxes Asking for Attached GPUs:** Passing whole physical GPUs via VFIO into ephemeral microVMs destroys multiplexing density and adds multi-second teardown/reset latency. Keep ephemeral code sandboxes CPU-only and invoke shared GPU inference services over the allowlisted egress proxy unless dedicated, long-lived GPU sessions (or MIG/SR-IOV partitions) justify the cost.

### Three-Stage Progressive Adoption & Contract Encapsulation

Before choosing Stage 1, 2, or 3, **encapsulate your sandbox control plane behind a stable internal contract**—accepting an immutable OCI image digest, resource/TTL caps, and a narrow `exec` / file I/O / MCP interface. Decoupling callers from the underlying runtime lets you graduate across stages and perform zero-downtime guest-kernel rolling drains without rewriting application or agent code.

1. **Stage 1 — Local-First or Single-Node Sandbox:** For early AI agent tooling or low-concurrency playgrounds, embed **Microsandbox** (`Apache-2.0`) on a KVM-capable Linux host or Apple Silicon dev workstation (or **Wasmtime** for Wasm-compatible scripts, or **`gVisor`** on non-KVM cloud VMs) with strict timeouts and default-deny egress.
2. **Stage 2 — Kubernetes-Native Warm Pools:** When multi-node horizontal scaling and declarative cluster operations are required, deploy **Kata Containers** or **gVisor** as a Kubernetes `RuntimeClass`, orchestrate pre-warmed pools with **`kubernetes-sigs/agent-sandbox`**, and enforce network boundaries with **Cilium** policies.
3. **Stage 3 — Bare-Metal Snapshot Fleet:** When workload volume reaches thousands of short-lived executions per minute and sub-50 ms resume latency directly governs user experience or compute spend, graduate to a dedicated bare-metal **Firecracker** or **Cloud Hypervisor** fleet using local NVMe `MAP_PRIVATE`/`uffd` snapshots, `dm-thin`/`Btrfs`/`OpenZFS` CoW overlays, and **SPIFFE/SPIRE** ephemeral identity federation.

> [!NOTE]
> **Real Switching Costs & Ecosystem Maturity:** Graduating from Stage 2 (Kubernetes) to Stage 3 (bespoke bare-metal Firecracker) is a steep organizational jump—not a simple config swap. It requires Linux kernel and hardware SRE staffing, bare-metal procurement lead times, and rebuilding scheduling, CNI networking, and observability outside Kubernetes. Similarly, calibrate adoption to ecosystem maturity: **Firecracker**, **gVisor**, and **Kata Containers** are battle-tested in large-scale production, whereas **`kubernetes-sigs/agent-sandbox`** (early `v1alpha1` CRDs) and **`Microsandbox`** are rapidly evolving projects whose APIs and operational tooling still experience breaking churn. Encapsulating them behind your own internal sandbox interface insulates product code from upstream API shifts.

### Socio-Technical & Human-Context Caveats

* **Dual-Kernel Patching Burden:** Moving from shared-kernel containers to microVMs doubles your kernel maintenance surface: platform engineers must now track and patch CVEs across *both* the host Linux kernel (KVM/VMM boundary) *and* the guest Linux kernel images baked into every warm pool and snapshot. Automate immutable image rebuilds and warm-pool rotation from day one.
* **Debugging Friction in Vanishing Environments:** Ephemeral sandboxes destroy their own crime scene upon teardown. When an AI agent's test suite fails or a user's playground crashes inside a microVM that existed for 1.8 seconds, engineers and users need immediate diagnostics. Stream structured `stdout`/`stderr`, exit codes, OOM-kill events, and resource telemetry into **OpenTelemetry** (`Apache-2.0`) and **Prometheus** (`Apache-2.0`) *before* destroying the CoW layer—and offer an opt-in, TTL-bounded forensic snapshot mode for authorized debugging.
* **Avoiding Security Theater:** Hardware virtualization solves *kernel escape*; it does **not** solve over-privileged credentials or unguarded network egress. A Firecracker microVM handed a long-lived admin database password or unrestricted outbound network access is still an instant production breach. Pair strong compute isolation with least-privilege egress proxies and short-lived identities every time.

---

## 10. Implementation Guardrails & Readiness Checklist

Before exposing an open-source ephemeral compute sandbox to untrusted users or autonomous AI agents, verify every guardrail below:

- [ ] **Isolation Verified Against Threat Model:** Untrusted code runs inside a KVM microVM (`Firecracker`, `Cloud Hypervisor`, `Kata Containers`, `Microsandbox`), user-space kernel (`gVisor`), or capability sandbox (`Wasmtime`)—never a raw shared-kernel container with ambient host privileges.
- [ ] **Default-Deny Egress, IPv6/CGNAT & Proxy Hardening:** Host-level `Cilium` or `nftables` rules block RFC 1918, CGNAT (`100.64.0.0/10`), IPv4 metadata (`169.254.169.254`), and IPv6 metadata/private ranges (`fd00:ec2::254`, `fe80::/10`, `fc00::/7`, `::ffff:169.254.169.254`) by default; approved egress routes through `Envoy Proxy` with DNS-rebinding protection and strict HTTP `CONNECT` port/IP restrictions.
- [ ] **Hard Resource, OOM & `vsock` DoS Caps:** Every sandbox enforces non-negotiable vCPU, cgroup v2 `memory.max`, PID, block IOPS, CoW data/metadata quotas, `vsock` frame/log byte caps, `oom_score_adj` host-daemon protection, and host-enforced wall-clock/idle TTL limits.
- [ ] **Snapshot, Entropy, Clock & Supply-Chain Hygiene:** Base images are signed/verified with `Sigstore`/`Cosign` before snapshotting; golden snapshots contain zero secrets; guest kernels are `>= 5.18` (`x86_64`) or `>= 6.10` (`aarch64`) with `VMGenID` verified, post-resume userspace PRNG reseeding enforced, and `VMClock`/time sync active.
- [ ] **Safe Nested Builds & Artifact Extraction:** Any required in-sandbox container execution uses rootless `Podman`, `Buildah`, or guest-local rootless `containerd`/`runc` inside a dedicated microVM guest kernel—never a host socket mount—and host artifact extraction enforces byte caps, symlink rejection, and canonical path checks.
- [ ] **Ephemeral Identity & Plane Separation:** Untrusted compute sandboxes sit on separate compute/network planes from GitOps hosting (`Argo CD`/`Flux` + `Envoy Gateway`), authenticated external calls use short-lived `SPIFFE/SPIRE` or OIDC credentials brokered by a host proxy, and any interactive previews use an isolated throwaway apex domain with sandboxed CSP.
- [ ] **Pre-Teardown Observability:** Exit codes, OOM/timeout reasons, startup/claim latencies, `dm-thin` metadata utilization, and warm-pool exhaustion metrics are exported to `OpenTelemetry`/`Prometheus` before scratch volumes are shredded.

---

## Related Articles

- [Sandbox and Ephemeral Identity Primitives](sandbox-ephemeral-identity-primitive.md) — pairing isolated compute sandboxes with short-lived OIDC and SPIFFE/SPIRE workload credentials.
- [Data Isolation Strategies: Designing Multi-Tenant and Multi-Stage Boundaries](data-isolation-multi-tenant-multi-stage.md) — enforcing multi-tenant and multi-stage boundaries across databases, caches, and object stores.
- [Air-Gapped Environment Development and Deployment: Data Isolation Behind the Wall](air-gapped-environment-development-deployment.md) — strict network-isolated execution and artifact promotion architectures.
- [From Source to Sandbox: Decoupling the Modern Open-Source Code Editor](../tools/decoupling-modern-code-editor.md) — separating developer editing interfaces from isolated remote execution environments.

## References

- [Firecracker MicroVM — Design & Snapshot Documentation (Apache-2.0)](https://github.com/firecracker-microvm/firecracker)
- [Agache et al. — Firecracker: Lightweight Virtualization for Serverless Applications (USENIX NSDI '20)](https://www.usenix.org/conference/nsdi20/presentation/agache)
- [Firecracker Snapshot Support & VMGenID Security Notes](https://github.com/firecracker-microvm/firecracker/blob/main/docs/snapshotting/snapshot-support.md)
- [Firecracker Randomness for Clones (`random-for-clones.md`)](https://github.com/firecracker-microvm/firecracker/blob/main/docs/snapshotting/random-for-clones.md)
- [Cloud Hypervisor — Rust-VMM Virtual Machine Monitor (Apache-2.0 / BSD-3-Clause)](https://github.com/cloud-hypervisor/cloud-hypervisor)
- [Kata Containers — Architecture & OCI VM Isolation (Apache-2.0)](https://github.com/kata-containers/kata-containers)
- [Confidential Containers (`CoCo`) — Documentation (Apache-2.0)](https://confidentialcontainers.org/docs/)
- [gVisor — Application Kernel for Containers (Apache-2.0)](https://gvisor.dev/docs/)
- [gVisor Architecture Guide — `systrap` Platforms](https://gvisor.dev/docs/architecture_guide/platforms/)
- [gVisor Architecture Guide — `directfs` Filesystem](https://gvisor.dev/docs/architecture_guide/filesystem/)
- [Wasmtime & WASI 0.2 / 0.3 Component Model Documentation — Bytecode Alliance (Apache-2.0 WITH LLVM-exception)](https://docs.wasmtime.dev/)
- [WebAssembly Component Model & WASI Specification](https://component-model.bytecodealliance.org/)
- [Microsandbox — Self-Hosted Local-First MicroVM Runtime & MCP SDK (Apache-2.0)](https://github.com/superradcompany/microsandbox)
- [`containers/libkrun` — Dynamic Library for Lightweight Virtual Machines (Apache-2.0)](https://github.com/containers/libkrun)
- [Kubernetes Agent Sandbox (`kubernetes-sigs/agent-sandbox`, Apache-2.0)](https://github.com/kubernetes-sigs/agent-sandbox)
- [OCI Runtime Specification (`opencontainers/runtime-spec`)](https://github.com/opencontainers/runtime-spec/blob/main/spec.md)
- [OASIS VIRTIO Specification v1.3 (`virtio-vsock`)](https://docs.oasis-open.org/virtio/virtio/v1.3/virtio-v1.3.html)
- [Podman & Buildah — Rootless Daemonless OCI Tooling (Apache-2.0)](https://podman.io/docs)
- [Envoy Proxy — L7 Egress & Credential Brokering Documentation (Apache-2.0)](https://www.envoyproxy.io/docs/envoy/latest/)
- [Cilium Network Policies Documentation (Apache-2.0 / GPL-2.0)](https://docs.cilium.io/en/stable/security/policy/)
- [Linux Kernel Core Scheduling (`PR_SCHED_CORE`) Documentation](https://docs.kernel.org/admin-guide/hw-vuln/core-scheduling.html)
- [SPIFFE / SPIRE — Workload Identity Standards (Apache-2.0)](https://spiffe.io/docs/latest/spiffe-about/overview/)
- [Sigstore / Cosign — Container & Artifact Signing (Apache-2.0)](https://docs.sigstore.dev/cosign/overview/)
- [Kubernetes Gateway API & Envoy Gateway (Apache-2.0)](https://gateway-api.sigs.k8s.io/)

## Changelog

- **Dec 3, 2026:** Completed multi-persona review (Reader, SME, Technical Architect); applied improvements ([Review Report](../../reviews/cloud-native/open-source-ephemeral-compute-sandboxes-review.md)).
- **Dec 3, 2026:** Initial publication (conceptually supersedes archived [Vercel Sandbox: An Ephemeral Compute Primitive](../../archive/cloud-native/vercel-sandbox.md)).
