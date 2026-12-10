# QEMU E2E design

Three workflows, one per OS:

- `.github/workflows/e2e-linux.yml`
- `.github/workflows/e2e-windows.yml`
- `.github/workflows/e2e-macos.yml`

Each workflow splits the flow into separate jobs:

| Job | Function |
|---|---|
| `preflight` | Validate runner prerequisites |
| `cache` | Check the clean OS cache |
| `provision` | Install the OS and GUI environment on cache miss |
| `boot` | Start a disposable overlay/clone |
| `kindle` | Create and attach the virtual Kindle volume |
| `test` | Build the product and run the full-flow suite |
| `cleanup` | Stop the VM (always) |
| `report` | Render and upload the report (always) |
| `gate` | Enforce the verdict last (always) |

The jobs share persistent state under `E2E_STATE_ROOT` (default
`$HOME/.cache/inkbridge-e2e`). They must run on the same self-hosted host:
one runner per label set. A QEMU VM started by `boot` stays alive while later
jobs run; `cleanup` stops it.

## Runner requirements

QEMU with KVM is not available on standard GitHub-hosted Linux runners. These
workflows therefore use self-hosted runners.

| Workflow | Runner labels | Host |
|---|---|---|
| Linux | `self-hosted`, `linux`, `x64`, `inkbridge-e2e`, `qemu`, `guest-linux` | Linux x64 with `/dev/kvm` |
| Windows | `self-hosted`, `linux`, `x64`, `inkbridge-e2e`, `qemu`, `guest-windows` | Linux x64 with `/dev/kvm`; Windows runs as a QEMU guest |
| macOS | `self-hosted`, `macOS`, `arm64`, `inkbridge-e2e`, `qemu`, `guest-macos` | Apple Silicon Mac |

Runner host naming:

- `inkbridge-devops-linux` — Linux host; may also run the Windows QEMU guest via the `guest-windows` label.
- `inkbridge-devops-windows` — reserved for a native Windows host.
- `inkbridge-devops-macos` — Apple Silicon host for the macOS guest.

Do not use machine-specific names such as a Windows account name as the runner
or host name.

Linux/Windows host packages:

```bash
sudo apt-get install -y \
  qemu-system-x86 qemu-utils cloud-image-utils genisoimage \
  parted dosfstools mtools ovmf mingw-w64 zip \
  imagemagick curl jq aria2
```

Downloads use `aria2c` with 8 connections by default. Set
`ARIA2_CONNECTIONS` to change it; `curl` is the fallback.

Install Go 1.24.4 or newer on the runner; the guest installs its own GUI
libraries, but the host builds the product binary.



The runner user needs read/write access to `/dev/kvm` and a persistent home
directory for the image cache.

macOS host:

```bash
brew install cirruslabs/cli/tart go
```

The macOS guest runs through Tart (Apple Virtualization.framework), because
Apple's license permits macOS virtualization only on Apple-branded hardware and
QEMU cannot boot current macOS guests reliably. The workflow is still VM-based,
cached, snapshotted and disposable. The runner needs a logged-in GUI session so
Fyne can create a window; Tart exposes the VM display through VNC.

## Cache

The cache is local to the runner, not `actions/cache`: a Windows qcow2 plus
overlays can exceed the 10 GB repository cache limit.

Default locations:

- Linux: `$HOME/.cache/inkbridge-e2e`
- macOS: `$HOME/Library/Caches/inkbridge-e2e`

Override with the repository variable `QEMU_CACHE_ROOT`.

Layout:

```text
$QEMU_CACHE_ROOT/
  linux/
    base/ubuntu-noble-server-cloudimg-amd64.img
    golden.qcow2
    metadata.json
  windows/
    base/windows11-eval.iso
    golden.qcow2
    OVMF_VARS.fd
    metadata.json
  macos/
    metadata.json            # Tart base VM is stored by Tart
  ssh/id_ed25519{,.pub}      # runner-local guest key
```

`metadata.json` stores the cache revision. Bump `QEMU_IMAGE_REVISION` to force a
rebuild. Each run creates a qcow2 overlay or a Tart clone; the golden image is
never mutated.

## OS configuration contract

| OS | Base | GUI | Login / access | Test channel |
|---|---|---|---|---|
| Linux | Debian 13 genericcloud minimal | XFCE on `:0` via LightDM | `runner` autologin, SSH key, `xhost +local:` | SSH + QMP screenshots |
| Windows | Windows 11 Enterprise/LTSC Evaluation | Full desktop, CJK fonts | `runner` local admin autologon, OpenSSH key | SSH + QMP screenshots |
| macOS | Apple Silicon Tart base | macOS desktop | `admin`, SSH key | SSH + Tart VNC/screencapture |

VM hardware:

- Linux: Q35 + KVM, virtio disk/net, XHCI for the Kindle USB disk.
- Windows: Q35 + OVMF, AHCI disk, e1000e NIC, XHCI for the Kindle USB disk.
- macOS: Apple Virtualization via Tart; Kindle volume is an attached DMG.

The self-hosted runner must have KVM for Linux/Windows, and Apple Silicon for
macOS. Hosted `ubuntu-latest` is not sufficient.

## Provisioning

### Linux

- Downloads the official Debian 13 genericcloud image and verifies
  `SHA512SUMS`.
- Creates a NoCloud seed ISO with cloud-init.
- Boots, waits for SSH, installs a minimal XFCE desktop with LightDM
  autologin, CJK fonts, GL/ImageMagick and xdotool.
- Enables `xhost +local:` at XFCE startup so the SSH test driver can open
  windows on `:0`.
- Shuts down, compresses the disk to `golden.qcow2`.

### Windows

- Requires a direct Windows 11 Enterprise Evaluation (or Enterprise LTSC
  Evaluation) ISO URL in the `WINDOWS_ISO_URL` secret. The ISO is not
  redistributed.
- Renders `scripts/qemu/windows-autounattend.xml` with a random local admin
  password and the runner SSH public key.
- Installs with QEMU + OVMF, Q35, IDE disk and e1000e NIC, so no virtio driver
  injection is needed.
- Uses LabConfig bypasses for TPM/Secure Boot checks.
- Installs OpenSSH Server and the administrator authorized key on first logon.
- Shuts down, saves `OVMF_VARS.fd`, compresses the disk to `golden.qcow2`.

The first Windows install is the slow path (20-60 minutes). Later runs restore
the cache and boot in a few minutes.

Do not use WinPE or third-party "mini Windows" ISOs for this suite:

- WinPE is a deployment environment, not a full Windows desktop. It lacks the
  normal installer, shell, tray, browser authentication and persistent user
  session that InkBridge exercises.
- Third-party "mini Windows" images are unofficial, frequently unlicensed and
  not representative of a supported Windows install.
- If a smaller official image is needed, use the official Windows 11 Enterprise
  LTSC Evaluation ISO and point `WINDOWS_ISO_URL` at it.

### macOS

- Clones a Cirrus Labs macOS base VM with Tart.
- Injects the runner SSH key through `tart exec`.
- Caches the base VM; each run clones it, runs the suite, then deletes the clone.

## Kindle volume

Linux/Windows:

- 512 MiB raw image.
- MBR partition table, one FAT32 partition, label `Kindle`.
- Populated with `documents/My Clippings.txt`, a test AZW3 placeholder,
  a `Title_<ASIN>.azw3` cloud-style alias, matching `.sdr` sidecars and
  fixture metadata. The ASIN suffix is 10 uppercase alphanumeric characters
  (or a 20-32 character Kindle content hash); the product's
  `splitASINSuffix` treats only that form as an alias.
- Sidecar layout:
  `documents/测试书_B012345678.sdr/测试书_B012345678.azw3f` and `.azw3r`
  contain minimal KRDS position records generated by
  `scripts/qemu/krds_fixture.py`.
- Attached to the running guest through QMP as `usb-storage` on an XHCI
  controller. The guest sees a removable USB disk.

macOS:

- 512 MiB MS-DOS DMG, label `Kindle`.
- Copied into the guest and attached with `hdiutil` at `/Volumes/Kindle`.
- Apple Virtualization does not expose arbitrary USB mass storage, so the
  volume is attached as a disk image. The product still exercises its
  `/Volumes/Kindle` detection path.

## Full-flow suite contract

The runner expects the product repository to provide:

- `tests/e2e/full-flow-linux.sh`
- `tests/e2e/full-flow-windows.ps1`
- `tests/e2e/full-flow-macos.sh`

The suite prints one line per case:

```text
E2E_STEP <name> <PASS|FAIL|SKIP> <detail>
```

It must run all cases even after a failure and exit non-zero if any required
case failed. If the product suite is absent, the workflow runs the built-in
smoke suite in `scripts/e2e/guest/`, which covers install, launch, Kindle
detection, restart and optional session startup.

The host takes a QEMU/Tart screenshot after each `E2E_STEP` line.

## Secrets and variables

Repository secrets:

| Name | Required | Purpose |
|---|---|---|
| `WEREAD_CREDENTIALS_B64` | for `online=true` | Base64 of `credentials.json`; decoded to a 0600 temp file |
| `WINDOWS_ISO_URL` | for Windows | Direct Windows 11 evaluation ISO URL |
| `WINDOWS_ISO_SHA256` | optional | Expected Windows ISO checksum |
| `PRODUCT_TOKEN` | optional | Read token if InkBridge is private |

Repository variables:

| Name | Purpose |
|---|---|
| `E2E_STATE_ROOT` | Persistent root for cache, work, and reports; default `$HOME/.cache/inkbridge-e2e` |
| `QEMU_CACHE_ROOT` | Override the cache path only |
| `QEMU_CACHE_COMPRESS` | `1` compresses golden qcow2; default `0` for faster boots |
| `QEMU_IMAGE_REVISION` | Cache revision; bump to force a rebuild |
| `DEBIAN_RELEASE` | Debian codename, default `trixie` |
| `DEBIAN_VERSION` | Debian version, default `13` |
| `DEBIAN_IMAGE_URL` | Debian genericcloud qcow2 URL override |
| `DEBIAN_SUMS_URL` | Debian SHA512SUMS URL override |
| `WINDOWS_ISO_URL` | Public/non-signed Windows ISO URL; a secret of the same name takes precedence |
| `WINDOWS_ISO_SHA256` | Optional ISO checksum; secret takes precedence |
| `WINDOWS_IMAGE_INDEX` | Windows WIM index, default `1` (Enterprise/LTSC Evaluation) |
| `ARIA2_CONNECTIONS` | Download connections, default `8` |
| `TART_BASE_IMAGE` | macOS base image, default `ghcr.io/cirruslabs/macos-sonoma-base:latest` |

Put only public, non-signed URLs in variables. Variables are not masked in logs;
use secrets for URLs with tokens, SAS signatures or cookies.

The `e2e` environment should require reviewers for secret access.

## Trigger

Manual:

```bash
gh workflow run e2e-linux.yml --repo robinhoo1973/InkBridge-DevOps -f product_ref=main
gh workflow run e2e-windows.yml --repo robinhoo1973/InkBridge-DevOps -f product_ref=main
gh workflow run e2e-macos.yml --repo robinhoo1973/InkBridge-DevOps -f product_ref=main
```

From InkBridge, send a `repository_dispatch` event of type `inkbridge-e2e`
with `product_ref` (and optionally `online` / `kindle`) in `client_payload`.
Use string values for the optional flags.

## Failure triage

`.github/workflows/e2e-triage.yml` listens for completed `e2e-linux`,
`e2e-windows` and `e2e-macos` runs. On failure it:

1. Downloads the run's `e2e-<os>-report` artifact.
2. Extracts verdict, phase and case status from `results.json`.
3. Opens one issue per failed run, deduplicated by run ID.

The issue is the agent handoff point. Classify `infra`, `session`, `fixture` or
`product` before changing code; only `fixture` and `product` are safe for an
automated fix.

## Report

Every workflow always:

1. Renders `report.md`, `report.html`, `results.json` in the persistent report
   directory (`$REPORT_DIR`).
2. Writes `verdict` and `summary.txt` there.
3. Uploads the whole report directory as `e2e-<os>-report` (30 days).
4. Writes the job summary.
5. Fails last if the verdict is not `PASS`.

Logs are redacted for token/cookie patterns before upload. Raw credentials are
never written under `$REPORT_DIR`.

## Known limits

- Windows install media must be supplied by the operator; the repository does
  not redistribute ISO files.
- macOS requires Apple hardware. Linux QEMU cannot legally run macOS.
- The built-in suite is a smoke baseline. Full product coverage must come from
  the product repository suite.
- Amazon Send to Kindle login and cloud delivery are not simulated. They need a
  live Amazon OAuth account, device registration and Amazon's service. The FAT32
  volume and the eink-emulator only cover local Kindle storage/firmware. Cloud
  coverage requires a product-side mock seam or an optional live-account lane.
- WeRead QR login is not simulated either; the suite injects a saved
  `credentials.json` through `WEREAD_CREDENTIALS_B64`.
- The macOS screenshot path uses `screencapture` inside the guest and falls back
  to VNC. The runner must grant Screen Recording permission for reliable
  screenshots.
