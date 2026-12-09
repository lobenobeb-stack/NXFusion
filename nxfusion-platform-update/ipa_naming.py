"""Exact-anchor export naming changes for Orion's private CI build."""
import ast

OLD_OUTPUT = "output=root/'output'/('nxfusion.ipa' if platform=='ios' else 'NXFusionGame.app')"
NEW_OUTPUT = "output=root/'output'/('NXFusion.ipa' if platform=='ios' else 'NXFusionGame.app')"
OLD_TEST = "self.assertEqual(out.name,'nxfusion.ipa')"
NEW_TEST = "self.assertEqual(out.name,'NXFusion.ipa')"
OLD_ARTIFACT = 'name: NXFusion-Orion-${{ inputs.platform }}-${{ github.run_id }}'
NEW_ARTIFACT = "name: ${{ inputs.platform == 'ios' && 'NXFusion-IPA' || 'NXFusion-macOS' }}-${{ github.run_id }}"


def replace_exact(source, old, new):
    if source.count(new) == 1 and source.count(old) == 0:
        return source
    if source.count(old) != 1 or new in source:
        raise ValueError('Unexpected Orion export naming anchor; no files changed.')
    return source.replace(old, new, 1)


def build(source):
    result = replace_exact(source, OLD_OUTPUT, NEW_OUTPUT)
    ast.parse(result)
    return result


def tests(source):
    result = replace_exact(source, OLD_TEST, NEW_TEST)
    ast.parse(result)
    return result


def workflow(source):
    return replace_exact(source, OLD_ARTIFACT, NEW_ARTIFACT)
