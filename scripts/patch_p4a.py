#!/usr/bin/env python3
"""Patch p4a source code to respect android.build_tools_version from buildozer.spec."""

import sys
import os

def patch_toolchain(p4a_dir):
    """Patch toolchain.py to use spec's build_tools_version instead of picking max."""
    toolchain = os.path.join(p4a_dir, 'pythonforandroid', 'toolchain.py')
    with open(toolchain, 'r') as f:
        content = f.read()

    old = """            build_tools_versions = os.listdir(join(ctx.sdk_dir,
                                                   'build-tools'))
            build_tools_version = max_build_tool_version(build_tools_versions)"""
    new = """            spec_bt = getattr(ctx, 'android_build_tools_version', None)
            if spec_bt:
                build_tools_version = spec_bt
            else:
                build_tools_versions = os.listdir(join(ctx.sdk_dir,
                                                       'build-tools'))
                build_tools_version = max_build_tool_version(build_tools_versions)"""

    content = content.replace(old, new)

    with open(toolchain, 'w') as f:
        f.write(content)

    print(f"Patched {toolchain}")


def patch_build(p4a_dir):
    """Patch bootstraps/common/build/build.py to use P4A_BUILD_TOOLS_VERSION env var."""
    buildpy = os.path.join(p4a_dir, 'pythonforandroid', 'bootstraps', 'common', 'build', 'build.py')
    with open(buildpy, 'r') as f:
        content = f.read()

    old = """    build_tools_versions = [x for x in listdir(join(sdk_dir, 'build-tools')) if x not in ignored]
    build_tools_version = max_build_tool_version(build_tools_versions)"""
    new = """    spec_bt = os.environ.get('P4A_BUILD_TOOLS_VERSION', None)
    if spec_bt:
        build_tools_version = spec_bt
    else:
        build_tools_versions = [x for x in listdir(join(sdk_dir, 'build-tools')) if x not in ignored]
        build_tools_version = max_build_tool_version(build_tools_versions)"""

    content = content.replace(old, new)

    with open(buildpy, 'w') as f:
        f.write(content)

    print(f"Patched {buildpy}")


if __name__ == '__main__':
    p4a_dir = sys.argv[1]
    patch_toolchain(p4a_dir)
    patch_build(p4a_dir)
    print('p4a patched successfully')
