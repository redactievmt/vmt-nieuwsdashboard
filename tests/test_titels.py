import importlib
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _titel_check(titel, code):
    env = {k: v for k, v in os.environ.items() if k != "NIEUWS_TITEL"}
    if titel:
        env["NIEUWS_TITEL"] = titel
    return subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                          capture_output=True, text=True)


def test_bakkerswereld_heeft_eigen_naam_en_zelfde_kolommen():
    result = _titel_check("bakkerswereld", (
        "from app.topics import KOP, COLUMNS, TOPICS, food_pass;"
        "print(KOP); print(len(COLUMNS)); print(len(TOPICS));"
        "print(food_pass('streng', 'Nieuwe croissant met boter'));"
        "print(food_pass('streng', 'Vleesverwerkers investeren'))"))
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["Bakkerswereld", "4", "13", "True", "False"]


def test_vmt_blijft_de_standaard():
    result = _titel_check("", "from app.topics import KOP, LOGO_BESTAND; print(KOP, LOGO_BESTAND)")
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["Nieuwsdashboard", "vmt-logo.png"]
