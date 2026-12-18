"""The Lean interface.

This is the only component allowed to declare that something is proved. It runs the Lean
kernel and reports what the kernel said, including which axioms the declaration depends on.

Nothing here interprets a proof attempt optimistically: a file that does not compile, a
declaration that uses ``sorry``, or a declaration that depends on an axiom outside the
standard set all count as failure.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Sequence

#: Axioms a declaration may depend on. Anything else is treated as an unreviewed
#: assumption, which the specification forbids.
STANDARD_AXIOMS = frozenset(
    {
        "propext",
        "Classical.choice",
        "Quot.sound",
        "Lean.ofReduceBool",
        "Lean.ofReduceNat",
        "Lean.trustCompiler",
    }
)

_AXIOM_RE = re.compile(r"depends on axioms:\s*\[([^\]]*)\]")
_NO_AXIOM_RE = re.compile(r"does not depend on any axioms")
_AXIOM_LINE_RE = re.compile(r"'([^']+)' depends on axioms:\s*\[([^\]]*)\]")
_NO_AXIOM_LINE_RE = re.compile(r"'([^']+)' does not depend on any axioms")


@dataclass
class LeanResult:
    """The outcome of one Lean invocation."""

    ok: bool
    stdout: str = ""
    stderr: str = ""
    errors: list[str] = field(default_factory=list)
    axioms: list[str] = field(default_factory=list)
    elapsed: float = 0.0
    detail: str = ""

    def summary(self) -> str:
        if self.ok:
            axioms = ", ".join(self.axioms) if self.axioms else "none"
            return f"verified by the Lean kernel ({self.elapsed:.1f}s); axioms: {axioms}"
        if self.errors:
            return f"not verified: {self.errors[0]}"
        return f"not verified: {self.detail or 'unknown reason'}"


class LeanRunner:
    """Run Lean against a BioLib checkout, locally or over ssh.

    ``host`` selects remote execution, which is how the discovery engine reaches the build
    machine. The remote project directory must already contain a built library; this class
    does not build anything.
    """

    PROBE_DIR = ".biolib_probe"

    def __init__(
        self,
        project_dir: Path,
        host: Optional[str] = None,
        timeout: int = 300,
        remote_project_dir: Optional[str] = None,
    ):
        self.project_dir = Path(project_dir)
        self.host = host
        self.timeout = timeout
        self.remote_project_dir = remote_project_dir or str(self.project_dir).replace("\\", "/")
        self._cache: dict[tuple[str, str], "LeanResult"] = {}

    # ------------------------------------------------------------------ plumbing

    def _remote_project_dir(self) -> str:
        return self.remote_project_dir

    def _write_probe(self, source: str) -> tuple[str, str]:
        name = f"probe_{uuid.uuid4().hex[:12]}.lean"
        local = Path(tempfile.gettempdir()) / name
        local.write_text(source, encoding="utf-8")
        return name, str(local)

    def _run_local(self, name: str, local_path: str) -> tuple[int, str, str]:
        probe_dir = self.project_dir / self.PROBE_DIR
        probe_dir.mkdir(parents=True, exist_ok=True)
        target = probe_dir / name
        target.write_text(Path(local_path).read_text(encoding="utf-8"), encoding="utf-8")
        try:
            proc = subprocess.run(
                ["lake", "env", "lean", f"{self.PROBE_DIR}/{name}"],
                cwd=str(self.project_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout,
            )
            return proc.returncode, proc.stdout, proc.stderr
        finally:
            target.unlink(missing_ok=True)

    def _run_remote(self, name: str, local_path: str) -> tuple[int, str, str]:
        remote_dir = f"{self._remote_project_dir()}/{self.PROBE_DIR}"
        subprocess.run(
            ["ssh", "-o", "BatchMode=yes", self.host, f"mkdir -p {remote_dir}"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=self.timeout,
        )
        scp = subprocess.run(
            ["scp", "-o", "BatchMode=yes", local_path, f"{self.host}:{remote_dir}/{name}"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=self.timeout,
        )
        if scp.returncode != 0:
            return scp.returncode, scp.stdout, scp.stderr
        command = (
            f"cd {self._remote_project_dir()} && "
            f'export PATH="$HOME/.elan/bin:$PATH" && '
            f"lake env lean {self.PROBE_DIR}/{name} 2>&1"
        )
        proc = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", self.host, command],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=self.timeout,
        )
        return proc.returncode, proc.stdout, proc.stderr

    # ------------------------------------------------------------------ verification

    def verify(self, source: str, theorem: str) -> LeanResult:
        """Check ``source`` and report the axioms ``theorem`` depends on.

        The source is used verbatim except for an appended ``#print axioms`` line, so the
        caller controls exactly what is claimed. Identical requests are answered from a
        cache, because many candidates share one formal statement and re-running the kernel
        on the same text would only cost time, not add information.
        """

        full_source = source.rstrip() + f"\n\n#print axioms {theorem}\n"
        key = (theorem, full_source)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        name, local_path = self._write_probe(full_source)
        started = time.time()
        try:
            if self.host:
                code, stdout, stderr = self._run_remote(name, local_path)
            else:
                code, stdout, stderr = self._run_local(name, local_path)
        except subprocess.TimeoutExpired:
            return LeanResult(
                ok=False, detail=f"Lean timed out after {self.timeout}s", elapsed=self.timeout
            )
        except OSError as exc:
            tool = "ssh" if self.host else "lake"
            return LeanResult(
                ok=False, detail=f"could not run {tool}: {exc}", elapsed=time.time() - started
            )
        finally:
            Path(local_path).unlink(missing_ok=True)
        elapsed = time.time() - started

        combined = "\n".join(part for part in (stdout, stderr) if part)
        errors = [
            line.strip()
            for line in combined.splitlines()
            if line.strip().startswith("error:") or "declaration uses 'sorry'" in line
        ]
        axioms = _extract_axioms(combined)
        unapproved = sorted(a for a in axioms if a not in STANDARD_AXIOMS)
        if unapproved:
            errors.append(f"depends on non-standard axioms: {', '.join(unapproved)}")

        ok = code == 0 and not errors
        result = LeanResult(
            ok=ok,
            stdout=stdout,
            stderr=stderr,
            errors=errors,
            axioms=axioms,
            elapsed=elapsed,
            detail="" if ok else (errors[0] if errors else f"exit code {code}"),
        )
        self._cache[key] = result
        return result

    def available(self) -> bool:
        """Whether a trivial declaration compiles, i.e. whether the toolchain is usable."""

        probe = (
            "import BioLib.Foundations.Basic\n\n"
            "theorem biolib_probe_ok : True := trivial\n"
        )
        return self.verify(probe, "biolib_probe_ok").ok

    def audit_axioms(self, theorem_names: Sequence[str]) -> dict[str, LeanResult]:
        """Check many existing declarations in one kernel invocation.

        This is used to register source-library metadata from an actual audit. A missing
        report line, a compilation error, or any unapproved axiom makes that declaration
        fail. Only identifier-shaped names are accepted because the footer is appended to a
        Lean file.
        """

        names = list(dict.fromkeys(str(name) for name in theorem_names))
        for name in names:
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_'.]*", name):
                raise ValueError(f"invalid Lean declaration name for audit: {name!r}")
        if not names:
            return {}
        source = "import BioLib\n\n" + "\n".join(f"#print axioms {name}" for name in names) + "\n"
        probe_name = f"audit_{uuid.uuid4().hex[:12]}.lean"
        local = Path(tempfile.gettempdir()) / probe_name
        local.write_text(source, encoding="utf-8")
        started = time.time()
        try:
            if self.host:
                code, stdout, stderr = self._run_remote(probe_name, str(local))
            else:
                code, stdout, stderr = self._run_local(probe_name, str(local))
        except subprocess.TimeoutExpired:
            elapsed = time.time() - started
            return {name: LeanResult(ok=False, detail=f"Lean timed out after {self.timeout}s", elapsed=elapsed) for name in names}
        except OSError as exc:
            elapsed = time.time() - started
            tool = "ssh" if self.host else "lake"
            return {name: LeanResult(ok=False, detail=f"could not run {tool}: {exc}", elapsed=elapsed) for name in names}
        finally:
            local.unlink(missing_ok=True)
        elapsed = time.time() - started
        combined = "\n".join(part for part in (stdout, stderr) if part)
        reports = parse_axiom_report(combined)
        results: dict[str, LeanResult] = {}
        compile_errors = [line.strip() for line in combined.splitlines() if line.strip().startswith("error")]
        for name in names:
            axioms = reports.get(name)
            if axioms is None:
                results[name] = LeanResult(ok=False, stdout=stdout, stderr=stderr, errors=compile_errors or ["no #print axioms report"], elapsed=elapsed, detail="the kernel emitted no axiom report for this declaration")
                continue
            unapproved = sorted(item for item in axioms if item not in STANDARD_AXIOMS)
            errors = list(compile_errors) + ([f"depends on non-standard axioms: {', '.join(unapproved)}"] if unapproved else [])
            ok = code == 0 and not errors
            results[name] = LeanResult(ok=ok, stdout=stdout, stderr=stderr, errors=errors, axioms=axioms, elapsed=elapsed, detail="" if ok else (errors[0] if errors else f"exit code {code}"))
        return results


def _extract_axioms(output: str) -> list[str]:
    match = _AXIOM_RE.search(output)
    if match:
        return [item.strip() for item in match.group(1).split(",") if item.strip()]
    if _NO_AXIOM_RE.search(output):
        return []
    return []


def parse_axiom_report(output: str) -> dict[str, list[str]]:
    """Parse one or more ``#print axioms`` reports into declaration -> axioms."""

    reports: dict[str, list[str]] = {}
    for match in _AXIOM_LINE_RE.finditer(output):
        reports[match.group(1)] = [item.strip() for item in match.group(2).split(",") if item.strip()]
    for match in _NO_AXIOM_LINE_RE.finditer(output):
        reports[match.group(1)] = []
    return reports


def _render_script(script: "str | Sequence[str]") -> str:
    """Normalise a tactic script to indented tactic lines."""

    lines = [script] if isinstance(script, str) else list(script)
    return "\n".join(f"  {line}" for line in lines)


def try_tactics(
    runner: LeanRunner,
    header: str,
    statement: str,
    theorem: str,
    tactic_scripts: "Sequence[str | Sequence[str]]",
) -> tuple[Optional[str], LeanResult]:
    """Try candidate tactic scripts until one is accepted by the kernel.

    Returns the script that worked and the result, or ``(None, last_result)``. A script is
    accepted only if the kernel accepts it *and* the declaration depends on standard axioms
    only.
    """

    last = LeanResult(ok=False, detail="no tactic script was tried")
    for script in tactic_scripts:
        body = _render_script(script)
        source = f"{header}\n\ntheorem {theorem} :\n    {statement} := by\n{body}\n"
        result = runner.verify(source, theorem)
        unapproved = sorted(set(result.axioms) - STANDARD_AXIOMS)
        if result.ok and not unapproved:
            return body, result
        if result.ok and unapproved:
            result = LeanResult(
                ok=False, stdout=result.stdout, stderr=result.stderr,
                errors=list(result.errors) + [f"depends on non-standard axioms: {', '.join(unapproved)}"],
                axioms=list(result.axioms), elapsed=result.elapsed,
                detail=f"depends on non-standard axioms: {', '.join(unapproved)}",
            )
        last = result
    return None, last
