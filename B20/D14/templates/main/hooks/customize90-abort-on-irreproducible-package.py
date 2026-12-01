#!/usr/bin/python3
import argparse
import pathlib
import re
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('chroot_path', type=pathlib.Path)
args = parser.parse_args()

if False:
    # If we install debian-repro-status inside the SOE (0.4 as at D14)
    stdout = subprocess.check_output(
        ['chroot', args.chroot_path,
         'debian-repro-status'],
        stderr=subprocess.STDOUT,
        text=True)
else:
    stdout = subprocess.run(
        ['debian-repro-status', '--dpkg-query-output=/dev/stdin'],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        input=subprocess.check_output(
            ['dpkg-query',
             '--show',
             # This format pattern is copy-pasted from rust-debian-repro-status source.
             # https://github.com/kpcyrd/debian-repro-status/blob/v0.4.0/src/dpkg.rs#L94
             '--showformat=${db:Status-Status} ${binary:Package} ${Architecture} ${Version}\n',
             '--root', args.chroot_path],
            text=True)).stdout

patterns_str = r'''
# These ARE reproducible.
.+ GOOD

# Boring status summaries (on stderr).
INFO  debian-repro-status > .+/.+ packages could not be reproduced.
INFO  debian-repro-status > Your system has .+% been reproduced.

# Upstream things that are 'nothing we can do, sigh'
... cpp-.+-x86-64-linux-gnu .+ BAD
... libnss3 .+ BAD
... (lib)?(python3.+-(minimal|stdlib)) .+ BAD
... (librsvg2.+|librav1e.+) .+ BAD
... libzxing4 .+ BAD
... linux-modules-.+ .+ BAD
... (mesa-libgallium|mesa-vulkan-drivers) .+ BAD
# reproduce.debian.net does not cover anything in non-free, so these are UNKNOWN not BAD
... (i965-va-driver-shaders|intel-media-va-driver-non-free) .+ UNKWN
# libdvd-pkg on NON-PrisonPC --template=desktop needs a compiler and a builder package.
... libdvd-pkg .+ UNKWN
... (gcc|g[+][+])-.+-x86-64-linux-gnu .+ BAD
# https://tests.reproducible-builds.org/debian/rb-pkg/unstable/amd64/openttd.html
# says it's because of fluidsynth and pre-2024 gcc
... openttd .+ BAD
# Things in contrib and non-free are not covered (UNKNWN).
# src:zfs-linux is contrib.
... (zfs-(dkms|zed)|zfsutils-linux|lib(nvpair3|uutil3|zfs7|zpool7)linux) .+ UNKWN

# TEMPORARY - REMOVE AFTER 2027-01-01
# <twb> "cannot write (No space left on device)" in https://reproduce.debian.net/amd64/api/v1/builds/296926/log
# <jochensp> twb: yes, we know
... linux-base-7.3..+-amd64 amd64 7.3.+ BAD
... rsyslog amd64 8.2610.0-3 BAD
... rsyslog-relp amd64 8.2610.0-3 BAD
... warzone2100-data all 4.7.0-3 BAD
# https://reproduce.debian.net/amd64/api/v1/builds/313677/log
... libgstreamer-plugins-bad1.0-0 amd64 1.28.9-1[+]b1 BAD

# PrisonPC metapackages
... (prisonpc-ersatz.*|prisonpc-bad-package-conflicts-.+|fonts-prisonpc.*) .+ UNKWN
# prayer is long EOL upstream and we still ship it unchanged since then :-(
... (prayer|prayer-templates-prisonpc|libc-client2007e|mlock) .+ UNKWN
# libdvd-pkg (in Debian) creates libdvdcss2 (not in Debian).  This is fine.
... libdvdcss2 .+ UNKWN
# we compile vlc for detainees without screenshot support (--disable-sout).
... (libvlc(-bin|5|core9)|vlc(-(bin|data|plugin-(base|qt|video-output)))?) .+ UNKWN
# we compile a localyesmod-ish detainee kernel and metapackage
... linux-image-.*inmate .+ UNKWN
# DLCs for Debian-packaged games, because detainees can't download them themselves
... prisonpc-openttd-extras .+ UNKWN
... prisonpc-wesnoth-addons .+ UNKWN
# Our thin wrapper around zfs send/recv
... cyber-zfs-backup .+ UNKWN
'''


patterns = {
    re.compile(line)
    for line in patterns_str.strip().splitlines()
    if line
    if not line.startswith('#')}

if unaccepted_risks := {
        line
        for line in stdout.strip().splitlines()
        if not any(pattern.fullmatch(line.strip())
                   for pattern in patterns)}:
    raise RuntimeError(
        'UNACCEPTED IRREPRODUCIBILITY RISK; '
        'A HUMAN MUST INVESTIGATE THIS',
        *unaccepted_risks)
