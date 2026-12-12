# Device report verification
Run from the NXFusion checkout after obtaining the original unsigned diagnostic IPA, its build-report.json, and the phone's graphics-report.json:

    python -m ci.verify_ios_gpu_report FusionGPU.ipa build-report.json graphics-report.json

The checker confirms the original package hash, source commit, and consistent fixture outcome. It does not authenticate the phone or verify that the package actually executed, and it cannot certify commercial gameplay. Failed or incomplete outcomes exit nonzero. Keep reports private until reviewed.
