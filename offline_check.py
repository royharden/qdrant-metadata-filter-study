"""Linux/WSL check runner: drop inherited credentials, then the proven network gate."""
import os
from pathlib import Path
import sys
import tempfile


def sanitized_env(home):
    # Allowlist: inherited credentials and configured exporters do not survive.
    return {
        "PATH": "/usr/bin:/bin",
        "HOME": home,
        "USERPROFILE": home,
        "XDG_CACHE_HOME": home,
        "XDG_CONFIG_HOME": home,
        "XDG_DATA_HOME": home,
        "TMPDIR": home,
        "LANG": "C.UTF-8",
        "OTEL_SDK_DISABLED": "true",
        "OTEL_TRACES_EXPORTER": "none",
        "OTEL_METRICS_EXPORTER": "none",
        "OTEL_LOGS_EXPORTER": "none",
        "DO_NOT_TRACK": "1",
        "HF_HUB_OFFLINE": "1",
        "HF_DATASETS_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }


def main():
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="osi49-", dir=root) as home:
        os.environ.clear()
        os.environ.update(sanitized_env(home))
        sys.path.insert(0, str(root))
        from network_gate import verify_tree

        # Proven OSI-60 gate: seccomp EACCES on connect/bind, inherited by a child.
        verify_tree()
        print(
            "network gate: IPv4/IPv6 connect+bind denied EACCES; inheritance verified",
            flush=True,
        )
        if "--preflight" in sys.argv:
            return
        attempts = []

        def audit(event, args):
            # Record the call and let seccomp deny it. Raising here would hide the OS denial.
            if event in {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto"}:
                attempts.append((event, tuple(args[1:])))

        sys.addaudithook(audit)
        import unittest

        suite = unittest.defaultTestLoader.discover(str(root), "test_*.py")
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        if not result.wasSuccessful():
            raise SystemExit(1)
        outbound = [item for item in attempts if item[0] != "socket.bind"]
        if outbound:
            raise RuntimeError(f"Outbound socket attempt: {outbound}")
        # urllib3 probes IPv6 at import by binding ::1:0. Policy must deny that bind.
        allowed_bind = (("::1", 0), ("::1", 0, 0, 0))
        for event, args in attempts:
            if event != "socket.bind" or not args or args[0] not in allowed_bind:
                raise RuntimeError(f"Unexpected socket attempt: {(event, args)}")
        import urllib3.util.connection as urllib3_connection

        if urllib3_connection.HAS_IPV6:
            raise RuntimeError("urllib3 IPv6 bind probe succeeded")
        print(
            "Observed Python socket attempts: "
            f"{len(attempts)} socket.bind to ::1:0 (urllib3 IPv6 probe); "
            "OS seccomp denied it (HAS_IPV6 is false). connect/getaddrinfo/sendto: 0"
        )


if __name__ == "__main__":
    main()
