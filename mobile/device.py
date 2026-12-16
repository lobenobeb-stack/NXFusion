"""NXFusion development signing and physical-device validation for an unpacked .app."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import tempfile
import time
import uuid

PINS = json.loads(Path(__file__).with_name("pins.json").read_text())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run(*args):
    return subprocess.check_output(args, stderr=subprocess.STDOUT)


def plist(path):
    return plistlib.loads(path.read_bytes())


def inspect(app, player):
    require(app.is_dir() and app.suffix == ".app", "Expected an unpacked app")
    require(not any(p.is_symlink() for p in app.rglob("*")), "Unexpected link in iOS bundle")
    bundle = plist(app / "Info.plist")["CFBundleIdentifier"]
    build = plist(app / "HyperBuild.plist")
    engine = build["framework_id"]
    require(re.fullmatch("[0-9a-f]{16}", engine) and build["shader_chain"] == PINS["mobile_chain"],
            "Invalid NXFusion engine metadata")
    probe = app / "Frameworks/DmGameProbe.framework"
    require(list(app.rglob("DmGameProbe.framework")) == ([probe] if player else []),
            "Unexpected game framework location or count")
    if player:
        info = plist(probe / "Info.plist")
        require(info["CFBundleExecutable"] == "DmGameProbe" and info["CFBundlePackageType"] == "FMWK"
                and info["CFBundleIdentifier"] == bundle + ".DmGameProbe"
                and (probe / "DmGameProbe").is_file(), "Invalid game framework")
        manifest = dict(line.split("\t", 1) for line in
                        (app / "ExportedGame/manifest.tsv").read_text().splitlines() if "\t" in line)
        require(manifest.get("framework_id") == engine and manifest.get("bundle_id") == bundle
                and manifest.get("title_id") and manifest.get("shaders") == "present",
                "NXFusion needs a matching player export with shaders")
        stamp = (app / "ExportedGame/documents/gameapp.framework").read_text().splitlines()
        require([s for s in stamp if s.startswith("framework_id=")] == ["framework_id=" + engine], "Missing or stale game export")
    else:
        require(bundle == PINS["mobile_bundle_id"], "Wrong builder identifier")
    return bundle


def entitlements(profile, bundle, device, identity):
    team, = profile["TeamIdentifier"]
    allowed = profile["Entitlements"]
    require(profile["ExpirationDate"] > datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
            and device in profile["ProvisionedDevices"], "Expired profile or unregistered device")
    require(identity.upper() in [hashlib.sha1(c).hexdigest().upper() for c in profile["DeveloperCertificates"]],
            "Signing certificate absent from profile")
    memory = "com.apple.developer.kernel.increased-memory-limit"
    require(allowed["application-identifier"] == team + "." + bundle
            and allowed["com.apple.developer.team-identifier"] == team
            and allowed.get("get-task-allow") is True and allowed.get(memory) is True,
            "Expected an explicit development profile with increased memory")
    return {k: allowed[k] for k in ("application-identifier", "com.apple.developer.team-identifier",
                                   "get-task-allow", memory)}


def sign(app, profile, identity, device, player, tmp):
    bundle = inspect(app, player)
    decoded = plistlib.loads(subprocess.check_output(["security", "cms", "-D", "-i", profile]))
    rights = entitlements(decoded, bundle, device, identity)
    ent = tmp / "entitlements.plist"
    ent.write_bytes(plistlib.dumps(rights))
    shutil.copyfile(profile, app / "embedded.mobileprovision")
    targets = sorted([*app.rglob("*.dylib"), *(p for p in app.rglob("*.framework") if p.is_dir())],
                     key=lambda p: len(p.parts), reverse=True)
    for target in targets + [app]:
        binary = target
        if target.is_dir():
            name = plist(target / "Info.plist")["CFBundleExecutable"]
            require(Path(name).name == name and name not in ("", ".", ".."), "Invalid executable")
            binary = target / name
        require(binary.is_file(), "Missing executable")
        run("xcrun", "lipo", binary, "-verify_arch", "arm64")
        binary.chmod(0o755)
        extra = ["--entitlements", ent] if target == app else []
        run("codesign", "--force", "--sign", identity, "--timestamp=none", *extra, target)
        run("codesign", "--verify", "--strict", target)
        details = run("codesign", "-dv", "--verbose=4", target).decode().splitlines()
        require("TeamIdentifier=" + rights["com.apple.developer.team-identifier"] in details,
                "Signature team mismatch")
    run("codesign", "--verify", "--deep", "--strict", app)
    return bundle


def launch(app, device, bundle, tmp):
    def ctl(*args):
        return run("xcrun", "devicectl", "device", *args)
    ctl("install", "app", "--device", device, app)
    token = str(uuid.uuid4())
    ctl("process", "launch", "--device", device, "--terminate-existing",
        "--environment-variables", json.dumps({"NXFUSION_LAUNCH_CHECK": token}), bundle)
    for i in range(60):
        time.sleep(2)
        receipt = tmp / str(i)
        try:
            ctl("copy", "from", "--device", device, "--domain-type", "appDataContainer",
                "--domain-identifier", bundle, "--source", "Documents/NXFusion.launch",
                "--destination", receipt)
        except subprocess.CalledProcessError:
            continue
        if receipt.is_file() and receipt.read_text() == token:
            return
    raise ValueError("NXFusion received no fresh engine frames from this launch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("profile", type=Path)
    parser.add_argument("identity", help="Development certificate SHA-1 fingerprint")
    parser.add_argument("udid")
    parser.add_argument("--player", action="store_true", help="Install and test an exported player")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        staged = tmp / args.app.name
        inspect(args.app, args.player)
        shutil.copytree(args.app, staged)
        bundle = sign(staged, args.profile, args.identity, args.udid, args.player, tmp)
        if args.player:
            launch(staged, args.udid, bundle, tmp)
            print("NXFusion verified player signatures and observed advancing engine frames.")
        else:
            run("xcrun", "devicectl", "device", "install", "app", "--device", args.udid, staged)
            print("NXFusion builder installed. Game validation remains pending.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.output.decode(errors="replace")) from error
