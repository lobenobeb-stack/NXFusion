"""Check the consistency of a device report with an original diagnostic IPA.
Not a signed attestation; cannot establish gameplay or authenticate the device.
"""
import argparse, hashlib, json, plistlib, re, zipfile
from pathlib import Path

def require(value, message):
    if not value: raise ValueError(message)

def load(path):
    with Path(path).open('rb') as f: raw=f.read(1024*1024+1)
    require(len(raw)<=1024*1024,'Report too large')
    data=json.loads(raw); require(isinstance(data,dict),'Expected JSON object'); return data

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def check(ipa, build, device):
    ipa=Path(ipa);build=load(build);device=load(device)
    require(build.get('schema')==1 and device.get('schema')==1,'Unknown schema')
    commit=build.get('commit');require(isinstance(commit,str) and re.fullmatch('[0-9a-f]{40}',commit),'Invalid build commit')
    require(build.get('sdk_link_passed') is True,'SDK link not verified')
    require(device.get('commit')==commit,'Device report source revision mismatch')
    record=build.get('ipa');require(isinstance(record,dict),'Missing IPA fingerprint')
    require(record.get('sha256')==digest(ipa) and record.get('bytes')==ipa.stat().st_size,'Original IPA mismatch')
    with zipfile.ZipFile(ipa) as z:
        name='Payload/FusionGPU.app/Info.plist'
        require(z.namelist().count(name)==1 and z.getinfo(name).file_size<=1024*1024,'Invalid app metadata')
        info=plistlib.loads(z.read(name))
    require(info.get('FusionSourceCommit')==commit and info.get('CFBundleIdentifier')=='org.nxfusion.gputest','Unexpected diagnostic bundle')
    require(type(device.get('native_bc_supported')) is bool,'Missing BC capability')
    require(isinstance(device.get('gpu'),str) and device['gpu'] not in ('','none','unknown'),'Missing GPU identity')
    require(isinstance(device.get('os'),str) and re.fullmatch(r'\d+(\.\d+){1,3}',device['os']),'Missing OS version')
    require(device.get('commercial_gameplay_verified') is False,'Unexpected gameplay claim')
    status=device.get('status');require(status in ('started','failed','passed'),'Unknown device status')
    metrics = {}
    passed=status=='passed'
    require(device.get('gpu_fixture_passed') is passed,'Inconsistent status')
    if passed:
        require(type(device.get('fixture_exit_code')) is int and device['fixture_exit_code']==0,'Nonzero fixture exit')
        require(isinstance(device.get('fixture_output'),str) and 'Metal upload and mip sampling passed (synthetic textures only)' in device['fixture_output'],'Missing fixture success marker')
        if 'FusionStreamSamples' in info:
            fields = ('samples','p50_ns','p95_ns','max_ns','metal_before','metal_sample_peak','metal_after')
            pattern = 'NVN stream ' + ' '.join(name + r'=([0-9]{1,20})' for name in fields)
            rows = re.findall('^' + pattern + '$', device['fixture_output'], flags=re.MULTILINE)
            require(len(rows)==1, 'Missing or ambiguous stream measurements')
            metrics = dict(zip(fields, map(int, rows[0])))
            require(metrics['samples']==info['FusionStreamSamples']==120, 'Incomplete stream exercise')
            require(0 < metrics['p50_ns'] <= metrics['p95_ns'] <= metrics['max_ns'], 'Invalid timing values')
            require(metrics['metal_before'] <= metrics['metal_sample_peak'], 'Invalid sampled Metal allocation')
    elif status=='failed':
        require(type(device.get('fixture_exit_code')) is int and device['fixture_exit_code']!=0,'Inconsistent failure exit')
    return {'synthetic_upload_and_readback':metrics,'source_commit':commit,'reported_device_gpu':device['gpu'],'reported_os':device['os'],'reported_native_bc_support':device['native_bc_supported'],'reported_fixture_status':status,'report_consistent_with_source_and_original_package':True,'device_identity_authenticated':False,'commercial_gameplay_verified':False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('ipa');p.add_argument('build_report');p.add_argument('device_report');a=p.parse_args();result=check(a.ipa,a.build_report,a.device_report);print(json.dumps(result,indent=2));return 0 if result['reported_fixture_status']=='passed' else 2
if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,plistlib.InvalidFileException) as e:raise SystemExit('Diagnostic check failed: '+str(e)) from None
