"""Disabling the distribution's stock site must not deactivate a site's own access and error logs."""

from __future__ import annotations

import hashlib
import os
import shlex
import shutil
import subprocess

import pytest

from meridian.provision.nginx import DISABLE_STOCK_NGINX_SITE


@pytest.mark.skipif(not shutil.which("md5sum"), reason="nginx uses Debian's conffile and checksum tools")
@pytest.mark.parametrize(
    "case", ["unmodified package", "edited package", "different site", "plain file", "unknown package"]
)
def test_only_the_unmodified_package_default_is_disabled(tmp_path, case: str) -> None:
    root = tmp_path / "etc/nginx"
    target = root / "sites-available/default"
    live = root / "sites-enabled/default"
    target.parent.mkdir(parents=True)
    live.parent.mkdir()
    target.write_text("distribution site\n")
    digest = hashlib.md5(target.read_bytes(), usedforsecurity=False).hexdigest()  # dpkg's conffile format
    if case == "different site":
        other = root / "sites-available/operator"
        other.write_text("operator site\n")
        live.symlink_to(other)
    elif case == "plain file":
        live.write_text("operator site\n")
    else:
        live.symlink_to(target)
    if case == "edited package":
        target.write_text("operator site using the default name\n")
    metadata = f" {target} {digest}" if case != "unknown package" else ""
    query = tmp_path / "dpkg-query"
    query.write_text(f"#!/bin/sh\nprintf '%s\\n' {shlex.quote(metadata)}\n")
    query.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}
    subprocess.run(["sh", "-c", DISABLE_STOCK_NGINX_SITE.replace("/etc/nginx", str(root))], env=env, check=True)
    assert live.exists() == (case != "unmodified package")
    assert target.is_file()


@pytest.mark.skipif(not shutil.which("md5sum"), reason="nginx uses Debian's conffile and checksum tools")
@pytest.mark.parametrize("case", ["unmodified package", "edited package", "symlink", "unknown package"])
def test_only_the_unmodified_nginx_org_conf_d_default_is_disabled(tmp_path, case: str) -> None:
    root = tmp_path / "etc/nginx"
    conf = root / "conf.d/default.conf"
    disabled = root / "conf.d/default.conf.disabled"
    conf.parent.mkdir(parents=True)
    stock_body = "server { listen 80; server_name localhost; }\n"
    if case == "symlink":
        other = tmp_path / "operator.conf"
        other.write_text(stock_body)
        conf.symlink_to(other)
        digest = hashlib.md5(stock_body.encode(), usedforsecurity=False).hexdigest()
    else:
        conf.write_text(stock_body)
        digest = hashlib.md5(conf.read_bytes(), usedforsecurity=False).hexdigest()
        if case == "edited package":
            conf.write_text("server { listen 80; server_name example.test; }\n")
    metadata = f" {conf} {digest}" if case != "unknown package" else ""
    query = tmp_path / "dpkg-query"
    # Return the conf.d/default.conf record only when nginx (not nginx-common) is queried.
    query.write_text(f'#!/bin/sh\nif [ "$3" = "nginx" ]; then printf "%s\\n" {shlex.quote(metadata)}; fi\n')
    query.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}
    subprocess.run(["sh", "-c", DISABLE_STOCK_NGINX_SITE.replace("/etc/nginx", str(root))], env=env, check=True)
    if case == "unmodified package":
        assert not conf.exists()
        assert disabled.is_file() and disabled.read_text() == stock_body
    else:
        assert conf.exists()
        assert not disabled.exists()
