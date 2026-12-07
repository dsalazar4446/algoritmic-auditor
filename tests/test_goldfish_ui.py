"""Real Chromium DOM contracts; only HTTP boundaries are synthetic."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def probe(name):
    result = subprocess.run(['node', str(ROOT / 'tests/goldfish_dom_probe.js'), name], cwd=ROOT, capture_output=True, text=True, timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr

def test_modal_and_report_use_server_step_ids():
    probe('identity')

def test_language_preference_is_captured_per_run():
    probe('language')

def test_late_snapshot_other_run_is_ignored():
    probe('stale')

def test_modal_focus_selection_survives_updates():
    probe('focus')

def test_hostile_narrative_and_case_are_inert():
    probe('hostile')

def test_download_matches_server_cases_and_steps():
    probe('download')

def test_canonical_snapshot_overrides_delayed_diagnostic_event():
    probe('canonical')

def test_english_dynamic_labels_and_reason():
    probe('copy')

def test_modal_resolves_certificate_reference():
    probe('references')
